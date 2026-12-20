#!/usr/bin/env python3
from __future__ import annotations
import copy,json,re
from typing import Any
from urllib.parse import urlsplit
SAFE_TYPES={'movie','tv','anime'}; SAFE_METHODS={'GET','POST'}
SAFE_HEADER_NAMES={'accept','accept-language','content-type','origin','referer','user-agent'}
SUPPORTED_BINDINGS={'id','slug','season','episode'}; BINDING=re.compile(r'\{binding:([A-Za-z0-9_.-]+)\}',re.I); PROOF_MODEL_VERSION=6
NON_PROVIDER_HOSTS={
    'api.themoviedb.org','graphql.anilist.co','kitsu.io','v3-cinemeta.strem.io','arm.haglund.dev',
    'github.com','raw.githubusercontent.com','google.com','www.google.com','google.co.in','www.google.co.in',
    'support.google.com','bing.com','www.bing.com','duckduckgo.com','html.duckduckgo.com',
    'yandex.com','www.yandex.com','googletagmanager.com','google-analytics.com',
    'gstatic.com','www.gstatic.com',
    'static.cloudflareinsights.com','cloudflareinsights.com','connect.facebook.net','doubleclick.net',
    'googlesyndication.com',
}

def cid(v): return str(v or '').strip().casefold().replace('_','-')
def safe_origin(v):
    t=str(v or '').strip().rstrip('/')
    try:p=urlsplit(t)
    except ValueError:return ''
    if p.scheme not in {'http','https'} or not p.hostname or p.username or p.password or p.query or p.fragment:return ''
    host=p.hostname.casefold().rstrip('.')
    if host in NON_PROVIDER_HOSTS or any(host.endswith('.'+blocked) for blocked in NON_PROVIDER_HOSTS):return ''
    port=f':{p.port}' if p.port else ''
    return f'{p.scheme}://{host}{port}'
def safe_route(v):
    r=str(v or '').strip()
    if not r or len(r)>800 or '${' in r or r.count('{')!=r.count('}') or not r.startswith(('/','http://','https://')):return ''
    if any(m.group(1).casefold() not in SUPPORTED_BINDINGS for m in BINDING.finditer(r)):return ''
    return r

def request_spec(recipe:dict[str,Any],user_agent:str,origin:str)->dict[str,Any]:
    method=str(recipe.get('method') or 'GET').upper()
    if method not in SAFE_METHODS: raise ValueError(f'unsupported method {method}')
    names={str(x or '').strip().casefold() for x in recipe.get('headerNames') or [] if str(x or '').strip()}
    if not names.issubset(SAFE_HEADER_NAMES): raise ValueError('unsupported headers')
    body_kind=str(recipe.get('bodyKind') or 'none').casefold(); response=str(recipe.get('response') or '').casefold(); h={}
    if 'accept' in names:h['Accept']='application/json,text/plain,*/*' if response=='json' else 'text/html,application/xhtml+xml,application/json,*/*'
    if 'accept-language' in names:h['Accept-Language']='fr-FR,fr;q=0.9,en;q=0.5'
    if 'user-agent' in names:
        if not user_agent or len(user_agent)>240: raise ValueError('unsafe/missing user agent')
        h['User-Agent']=user_agent
    if 'referer' in names:h['Referer']=origin+'/'
    if 'origin' in names:h['Origin']=origin
    if 'content-type' in names:
        if body_kind=='json':h['Content-Type']='application/json'
        elif body_kind=='form':h['Content-Type']='application/x-www-form-urlencoded'
        elif body_kind not in {'none',''}:raise ValueError('unsupported body kind')
    spec={'method':method,'headers':h}; body=recipe.get('body') if isinstance(recipe.get('body'),dict) else {}
    if method=='POST':
        if body_kind not in {'json','form'} or not body:raise ValueError('POST requires structured body')
        spec['bodyKind']=body_kind;spec['body']=copy.deepcopy(body)
    elif body:raise ValueError('GET cannot carry body')
    return spec

def compile_program(program:dict[str,Any],provider:str)->dict[str,Any]:
    if program.get('profile')!='adaptive_runtime_recovery' or int(program.get('revision') or 0)<5:raise ValueError('unsupported accepted program')
    o=program.get('options') if isinstance(program.get('options'),dict) else {}; ua=str(o.get('user_agent') or '').strip()
    types=list(dict.fromkeys(str(x).strip().casefold() for x in o.get('types') or [] if str(x).strip().casefold() in SAFE_TYPES))
    if not types:raise ValueError('missing types')
    recipes=[copy.deepcopy(x) for x in o.get('request_recipes') or [] if isinstance(x,dict) and x.get('executable') is True]
    if not recipes:raise ValueError('no executable recipes')
    base_origin=safe_origin(o.get('base_url'))
    learned_routes=[]
    for raw in [*(o.get('search_paths') or []),*(o.get('direct_paths') or [])]:
        route=safe_route(raw)
        if route.startswith('/') and route!='/' and route not in learned_routes:
            learned_routes.append(route)
    norm=[];seen_norm=set()
    for i,r in enumerate(recipes):
        origin=safe_origin(r.get('origin') or o.get('base_url'))
        if not origin:continue
        # Report actual unsupported provider-owned bindings before safe_route
        # filters the recipe; otherwise Brain sees a misleading missing-proof
        # error instead of why its generated program was not representable.
        declared={m.group(1).casefold() for m in BINDING.finditer(str(r.get('route') or ''))}
        if declared - SUPPORTED_BINDINGS:
            raise ValueError('unsupported provider-owned binding: '+','.join(sorted(declared-SUPPORTED_BINDINGS)))
        route=safe_route(r.get('route'))
        if not origin or not route:
            # Runtime observation can include identity/search-engine/analytics
            # navigation unrelated to the provider. Ignore that noise rather
            # than turning it into durable provider execution DATA.
            continue
        semantic=str(r.get('semanticType') or '').strip().casefold();lanes=[semantic] if semantic in SAFE_TYPES else types
        bindings=[str(x).strip().casefold() for x in r.get('requiredBindings') or [] if str(x).strip()]
        if any(x not in SUPPORTED_BINDINGS for x in bindings):raise ValueError('unsupported binding')
        # Coordinate bindings are request parameters, never upstream catalogue IDs.
        # ProviderBase already renders {season}/{episode} from the canonical request,
        # including season zero. Forbid them on movie lanes to prevent identity drift.
        if {'season','episode'}.intersection(bindings) and 'movie' in lanes:
            raise ValueError('episodic coordinate binding on movie lane')
        rb=[m.group(1).casefold() for m in BINDING.finditer(route)]
        if sorted(set(rb))!=sorted(set(bindings)) and (rb or bindings):raise ValueError('binding not route representable')
        response_kind=str(r.get('response') or 'html-or-text').casefold()
        if response_kind not in {'json','html-or-text'}:response_kind='html-or-text'
        row={
            'origin':origin,
            'route':route,
            'role':str(r.get('role') or 'other').casefold(),
            'semanticTypes':lanes,
            'bindings':bindings,
            'requestSpec':request_spec(r,ua,origin),
            'responseKind':response_kind,
            'streamProof':r.get('streamProof') is True,
        }
        key=json.dumps(row,sort_keys=True,separators=(',',':'))
        if key in seen_norm:continue
        seen_norm.add(key);norm.append(row)
    if not norm:raise ValueError('no provider-owned executable recipes')
    failure_class=str(o.get('experiment_failure_class') or '').strip().casefold()
    media_failures={'media_extraction_gap','playback_context_gap','chain_terminal_gap'}
    source_reader_origins=[]
    for raw_origin in (o.get('source_reader_origins') if isinstance(o.get('source_reader_origins'),list) else [])[:3]:
        origin=safe_origin(raw_origin)
        if origin and origin not in source_reader_origins:source_reader_origins.append(origin)
    source_owned_reader=(
        o.get('scripted_request_mining') is True
        and o.get('document_request_mining') is True
        and bool(source_reader_origins)
        and base_origin in source_reader_origins
    )
    if failure_class in media_failures and not any(x.get('streamProof') is True for x in norm) and not source_owned_reader:
        raise ValueError('no provider-owned stream-proof recipe')
    indep=[x for x in norm if not x['bindings']];dep=[x for x in norm if x['bindings']];search=[]
    for x in indep:
        ser=json.dumps({'route':x['route'],'requestSpec':x['requestSpec']})
        if any(t in ser for t in ('{query}','{tmdbId}','{imdbId}')):search.append(x)
    if not search:raise ValueError('no accepted search seed')
    srp=[{
        'base':x['origin'],
        'route':x['route'],
        'requestSpec':x['requestSpec'],
        'responseKind':x['responseKind'],
        'streamProof':x['streamProof'],
        'proofModelVersion':6,
        'sourceRole':'brain-accepted-runtime',
        'semanticTypes':x['semanticTypes'],
    } for x in search[:6]]
    pvp=[]
    for s in search:
        steps=[]
        for x in dep:
            if not set(x['semanticTypes']) & set(s['semanticTypes']):continue
            route=x['route']
            for b in x['bindings']:route=re.sub(r'\{binding:'+re.escape(b)+r'\}','{'+b+'}',route,flags=re.I)
            if not re.search(r'\{(?:id|slug)\}',route,re.I):raise ValueError('dependent recipe not representable')
            steps.append({
                'base':x['origin'],
                'route':route,
                'requestSpec':x['requestSpec'],
                'responseKind':x['responseKind'],
                'streamProof':x['streamProof'],
                'role':x['role'] if x['role'] in {'detail','episode','player','api','source'} else 'detail',
            })
        if steps:pvp.append({'searchBase':s['origin'],'searchRoute':s['route'],'searchRequestSpec':s['requestSpec'],'steps':steps[:8],'semanticTypes':s['semanticTypes'],'proofModelVersion':6,'sourceRole':'brain-accepted-provider-value-correlation'})
    search_types={t for s in search for t in s['semanticTypes']}
    if dep and not pvp and any(set(x['semanticTypes']) & search_types for x in dep):raise ValueError('lost dependent dataflow')
    # Independent terminal recipes do not belong to searchRequestPlan or the
    # value-bound traversal. Preserve their exact sanitized execution context
    # so a durable positive program can still justify and replay its proof.
    terminal=[{
        'base':x['origin'],
        'route':x['route'],
        'requestSpec':x['requestSpec'],
        'responseKind':x['responseKind'],
        'streamProof':True,
        'role':x['role'],
        'requiredBindings':x['bindings'],
        'semanticTypes':x['semanticTypes'],
        'proofModelVersion':6,
        'sourceRole':'brain-accepted-runtime',
    } for x in norm if x['streamProof'] is True]
    compiled={
        'schemaVersion':1,
        'provider':cid(provider),
        'source':'strict-brain-accepted-runtime-program',
        'acceptedProgramRevision':int(program.get('revision') or 0),
        'types':types,
        'origins':list(dict.fromkeys(x['origin'] for x in norm))[:24],
        'learnedRoutes':learned_routes[:32],
        'searchRequestPlan':srp,
        'providerValuePlan':pvp[:12],
        'terminalRequestPlan':terminal[:32],
        'experimentVariant':max(0,int(o.get('experiment_variant') or 0)),
        'experimentGeneration':max(1,int(o.get('experiment_generation') or 1)),
        'experimentFailureClass':str(o.get('experiment_failure_class') or ''),
    }
    runtime_options={
            'provider_name':str(o.get('provider_name') or provider).strip() or cid(provider),
            'base_url':base_origin,
            'types':types,
            'source_reader_origins':source_reader_origins,
            'scripted_request_mining':bool(o.get('scripted_request_mining')),
            'document_request_mining':bool(o.get('document_request_mining')),
            'dle_live_search':bool(o.get('dle_live_search')),
            'new_strategy_id':str(o.get('new_strategy_id') or ''),
            'experiment_failure_class':str(o.get('experiment_failure_class') or ''),
            'experiment_variant':max(0,int(o.get('experiment_variant') or 0)),
            'experiment_generation':max(1,int(o.get('experiment_generation') or 1)),
            'negative_memory_matches':max(0,int(o.get('negative_memory_matches') or 0)),
            'alias_search':bool(o.get('alias_search')),
            'runtime_response_salvage':bool(o.get('runtime_response_salvage')),
            'session_bootstrap':bool(o.get('session_bootstrap')),
            'repair_focus':str(o.get('repair_focus') or 'media-extraction'),
            'census_status':str(o.get('census_status') or ''),
            'endpoint_origins':list(dict.fromkeys([base_origin,*source_reader_origins]))[:32],
            'search_paths':learned_routes[:32],
            'direct_paths':[],
            'max_pages':max(2,min(int(o.get('max_pages') or 10),40)),
            'max_embeds':max(2,min(int(o.get('max_embeds') or 10),40)),
            'max_depth':max(1,min(int(o.get('max_depth') or 3),6)),
            'max_recipe_passes':max(1,min(int(o.get('max_recipe_passes') or 3),6)),
            'timeout_ms':max(2000,min(int(o.get('timeout_ms') or 12000),20000)),
            'user_agent':ua,
            'blocked_hosts':[str(v) for v in (o.get('blocked_hosts') or [])][:64],
            'blocked_path_patterns':[str(v) for v in (o.get('blocked_path_patterns') or [])][:64],
            'max_reader_attempts':max(1,min(int(o.get('max_reader_attempts') or 18),24)),
        'max_reader_route_visits':max(4,min(int(o.get('max_reader_route_visits') or 12),24)),
        'transition_prefixes':[str(x) for x in (o.get('transition_prefixes') or []) if str(x).strip()][:24],
        'request_recipes':copy.deepcopy([x for x in (o.get('request_recipes') or []) if isinstance(x,dict)][:32]),
        'contract_probes':copy.deepcopy([x for x in (o.get('contract_probes') or []) if isinstance(x,dict)][:6]),
    }
    if source_owned_reader:
        compiled['sourceOwnedNamedReader']={
            'schemaVersion':1,
            'scriptedRequestMining':True,
            'sourceReaderOrigins':source_reader_origins,
            'strategyId':str(o.get('new_strategy_id') or ''),
            'runtimeProfile':str(program.get('profile') or ''),
            'runtimeOptions':runtime_options,
        }
        compiled['origins']=list(dict.fromkeys([*compiled['origins'],*source_reader_origins]))[:24]
    else:
        raw_search=[str(x).strip() for x in o.get('search_paths') or [] if str(x).strip()]
        raw_direct=[str(x).strip() for x in o.get('direct_paths') or [] if str(x).strip() and '{binding:' not in str(x) and str(x).strip() not in {'/','/watch/'} and not str(x).strip().startswith('/?')]
        runtime_options['search_paths']=list(dict.fromkeys(raw_search))[:32]
        runtime_options['direct_paths']=list(dict.fromkeys(raw_direct))[:32]
        compiled['acceptedProgramRuntime']={
            'schemaVersion':1,
            'runtimeProfile':str(program.get('profile') or ''),
            'runtimeOptions':runtime_options,
        }
    return compiled

def find_accepted_program(report:dict[str,Any],provider:str)->dict[str,Any]:
    wanted=cid(provider);hits={}
    rows=[]
    rows.extend(report.get('acceptedRepairs') or [])
    for wave in report.get('waves') or []:
        if not isinstance(wave,dict):continue
        for batch in wave.get('batches') or []:
            if isinstance(batch,dict):rows.extend(batch.get('accepted') or [])
    for row in rows:
        if not isinstance(row,dict) or cid(row.get('provider'))!=wanted:continue
        p=row.get('acceptedProgram')
        if isinstance(p,dict) and p:
            hits[json.dumps(p,sort_keys=True,separators=(',',':'))]=copy.deepcopy(p)
    if len(hits)!=1:raise ValueError(f'{wanted}: expected exactly one unique acceptedProgram, found {len(hits)}')
    return next(iter(hits.values()))

def _merge_rows(primary:list[Any],existing:list[Any],limit:int)->list[Any]:
    out=[];seen=set()
    for row in [*primary,*existing]:
        if not isinstance(row,dict):continue
        key=json.dumps(row,sort_keys=True,separators=(',',':'))
        if key in seen:continue
        seen.add(key);out.append(copy.deepcopy(row))
        if len(out)>=limit:break
    return out

def apply_compiled(overrides:dict[str,Any],compiled:dict[str,Any])->dict[str,Any]:
    out=copy.deepcopy(overrides);provider=cid(compiled.get('provider'));patches=out.setdefault('provider_patches',{})
    if not isinstance(patches,dict):raise ValueError('provider_patches must be object')
    patch=patches.setdefault(provider,{})
    if not isinstance(patch,dict):raise ValueError(f'provider_patches.{provider} must be object')
    learned=[str(x) for x in compiled.get('learnedRoutes') or [] if str(x).startswith('/') and str(x)!='/' ]
    existing_learned=[str(x) for x in patch.get('learned_routes') or [] if str(x).strip()]
    patch['learned_routes']=list(dict.fromkeys([*learned,*existing_learned]))[:64]
    patch['search_request_plan']=_merge_rows(
        compiled.get('searchRequestPlan') or [],
        patch.get('search_request_plan') or [],
        6,
    )
    compiled_values=compiled.get('providerValuePlan') or []
    existing_values=patch.get('provider_value_plan') or []
    if compiled_values or existing_values:
        patch['provider_value_plan']=_merge_rows(compiled_values,existing_values,12)
    else:
        patch.pop('provider_value_plan',None)
    source_reader=compiled.get('sourceOwnedNamedReader')
    accepted_runtime=compiled.get('acceptedProgramRuntime')
    lego_script=''
    runtime_options={}
    if isinstance(source_reader,dict) and source_reader.get('scriptedRequestMining') is True:
        lego_script='scripts/provider_patches/source_owned_named_reader_runtime_v1.py'
        runtime_options=source_reader.get('runtimeOptions') if isinstance(source_reader.get('runtimeOptions'),dict) else {}
    elif isinstance(accepted_runtime,dict) and isinstance(accepted_runtime.get('runtimeOptions'),dict):
        lego_script='scripts/provider_patches/accepted_program_runtime_v1.py'
        runtime_options=accepted_runtime.get('runtimeOptions') or {}
    if lego_script:
        scripts=[str(x) for x in patch.get('provider_lego_scripts') or [] if str(x).strip()]
        if lego_script not in scripts:
            scripts.append(lego_script)
        patch['provider_lego_scripts']=scripts
        options=patch.get('provider_lego_options')
        if not isinstance(options,dict):
            options={}
        lego_options=copy.deepcopy(runtime_options)
        lego_options['provider']=provider
        options[lego_script]=lego_options
        patch['provider_lego_options']=options
    patch['brain_accepted_program']={
        'schema_version':1,
        'profile_revision':int(compiled.get('acceptedProgramRevision') or 0),
        'source':'strict-brain-accepted-runtime-program',
        'experiment_variant':max(0,int(compiled.get('experimentVariant') or 0)),
        'experiment_generation':max(1,int(compiled.get('experimentGeneration') or 1)),
    }
    return out

def main()->int:
    import argparse
    from pathlib import Path
    ap=argparse.ArgumentParser();ap.add_argument('--report',type=Path,required=True);ap.add_argument('--provider',required=True);ap.add_argument('--overrides',type=Path,required=True);ap.add_argument('--proposal',type=Path,required=True);ap.add_argument('--apply',action='store_true');args=ap.parse_args()
    report=json.loads(args.report.read_text());overrides=json.loads(args.overrides.read_text());program=find_accepted_program(report,args.provider);compiled=compile_program(program,args.provider);proposed=apply_compiled(overrides,compiled)
    payload={'schemaVersion':1,'provider':cid(args.provider),'compiled':compiled,'proposedOverrides':proposed};args.proposal.parent.mkdir(parents=True,exist_ok=True);args.proposal.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    if args.apply:args.overrides.write_text(json.dumps(proposed,ensure_ascii=False,indent=2)+'\n')
    print(f"FIELD_BRAIN_ACCEPTED_PROGRAM_V3 provider={cid(args.provider)} search_plans={len(compiled['searchRequestPlan'])} value_plans={len(compiled['providerValuePlan'])} apply={str(args.apply).lower()}")
    return 0

if __name__=='__main__':raise SystemExit(main())
