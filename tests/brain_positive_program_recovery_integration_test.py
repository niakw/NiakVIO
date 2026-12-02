import sys, tempfile, pathlib, json, copy, hashlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import recover_brain_positive_program_memory as recovery
import compile_brain_accepted_program_v3 as compiler
import brain_positive_program_memory as memory
from pathlib import Path
# Synthetic controls only; no external requests are executed.
program={'schemaVersion':1,'profile':'adaptive_runtime_recovery','revision':5,'options':{'base_url':'https://provider.example','types':['movie'],'experiment_failure_class':'media_extraction_gap','experiment_variant':4,'experiment_generation':2,'request_recipes':[{'route':'/search?q={query}','origin':'https://provider.example','role':'search','method':'GET','bodyKind':'none','body':{},'headerNames':['accept'],'response':'html-or-text','semanticType':'movie','requiredBindings':[],'streamProof':False,'executable':True},{'route':'/player/{binding:id}','origin':'https://provider.example','role':'player','method':'GET','bodyKind':'none','body':{},'headerNames':['accept','referer'],'response':'json','semanticType':'movie','requiredBindings':['id'],'streamProof':True,'executable':True}]}}
row={'provider':'demo','reason':'strict_playable_stream_improvement','profile':'adaptive_runtime_recovery','statusBefore':'no_streams','statusAfter':'healthy','playableBefore':0,'playableAfter':1,'acceptedProgram':program,'brainPlan':{'failureClass':'media_extraction_gap','signature':'demo-positive','experimentVariant':4,'experimentGeneration':2},'v3ProgramPersistence':{'status':'compiled'}}
with tempfile.TemporaryDirectory() as d:
 d=Path(d)
 def report(name,*rows):
  p=d/name;p.write_text(json.dumps({'acceptedProgramCompiledProviders':['demo'],'acceptedRepairs':rows}));return p
 good=report('good.json',row)
 invalid=report('invalid.json',dict(row,acceptedProgram={'syntheticInvalid':True}))
 malformed=report('malformed.json',dict(row,brainPlan={'experimentVariant':'bad'}))
 zero=report('zero.json',dict(row,playableAfter=0))
 for name,reports,expected,rejected in [('good',[good],1,0),('invalid-first',[invalid,good],1,1),('malformed-first',[malformed,good],1,1),('duplicate',[good,good],1,0),('invalid',[invalid],0,1),('malformed',[malformed],0,1),('zero',[zero],0,0)]:
  target=d/(name+'.memory.json');x=recovery.recover(reports,memory_path=target); assert x['recoveredRecordCount']==expected and x['durableRecordCount']==expected and len(x['rejected'])==rejected,x
  if expected:
   m=memory.load_memory(target);assert len(m['entries'])==1 and m['safety']['publicationAuthority'] is False
   fp=memory.provider_program_fingerprint('demo',path=target);assert len(fp)==64
   before=target.read_bytes();x2=recovery.recover(reports,memory_path=target);assert x2['durableRecordCount']==1 and target.read_bytes()==before
  print(name,'PASS')
 print('7/7 real compiler + memory integration scenarios PASS; zero network requests')
