// Offline generic data-transformation benchmark; no production repair authority.
import assert from "node:assert/strict";
const choices={"parse":["dot","comma"],"identity":["raw","normalized"],"unit":["gram","kg"],"duplicate":["first","latest"]};
const stages=Object.keys(choices);
function execute(program, rows){
  const observed={parse:[],identity:[],unit:[],duplicate:[]}, result=new Map();
  for(const row of rows){
    const text=row.mass;
    const number=program.parse==="comma"?(/^\d+(,\d+)?$/.test(text)?Number(text.replace(",",".")):NaN):(/^\d+(\.\d+)?$/.test(text)?Number(text):NaN);
    const id=program.identity==="normalized"?row.id.trim().toLowerCase():row.id;
    const grams=program.unit==="kg"?number*1000:number;
    observed.parse.push(Number.isFinite(number)?number:null);
    observed.identity.push(id);
    observed.unit.push(Number.isFinite(grams)?grams:null);
    if(!result.has(id)||(program.duplicate==="latest"&&result.get(id).rev<row.rev))result.set(id,{id,grams:Number.isFinite(grams)?grams:null,rev:row.rev});
  }
  observed.duplicate=[...result.values()].sort((a,b)=>a.id.localeCompare(b.id));
  return observed;
}

function eq(a,b){return JSON.stringify(a)===JSON.stringify(b)}

function evaluate(program, oracle){
  const got=execute(program,oracle.rows);
  const failing=stages.filter(stage=>!eq(got[stage],oracle.expected[stage]));
  return {pass:failing.length===0,first:failing[0]||null,failed:failing.length};
}

function candidates(program){
  return stages.flatMap(stage=>choices[stage].filter(v=>v!==program[stage]).map(v=>({...program,[stage]:v})));
}

function guided(program, oracle, budget){
  let current={...program}, evaluations=1, history=[];
  let state=evaluate(current,oracle);
  const seen=new Set([JSON.stringify(current)]);
  while(!state.pass&&evaluations<budget){
    const stage=state.first;
    const candidate=candidates(current).find(c=>c[stage]!==current[stage]&&!seen.has(JSON.stringify(c)));
    if(!candidate)break;
    seen.add(JSON.stringify(candidate));const next=evaluate(candidate,oracle);evaluations++;
    if(next.pass||stages.indexOf(next.first)>stages.indexOf(stage)){
      history.push(stage);current=candidate;state=next;
    }else break;
  }
  return {program:current,evaluations,pass:state.pass,history};
}

function isolated(program,oracle,budget){
  const initial=evaluate(program,oracle);let evaluations=1;
  if(initial.pass)return {program,evaluations,pass:true};
  for(const candidate of candidates(program)){
    if(evaluations>=budget)break;
    const state=evaluate(candidate,oracle);evaluations++;
    if(state.pass)return {program:candidate,evaluations,pass:true};
  }
  return {program,evaluations,pass:false};
}

function exhaustive(program,oracle){
  let evaluations=0;
  for(const parse of choices.parse)for(const identity of choices.identity)for(const unit of choices.unit)for(const duplicate of choices.duplicate){
    const p={parse,identity,unit,duplicate};evaluations++;
    if(evaluate(p,oracle).pass)return {program:p,evaluations,pass:true};
  }
  return {program,evaluations,pass:false};
}

function benchmark(){
  const row=(id,mass,rev)=>({id,mass,rev});
  const expected=(parse,identity,unit,duplicate)=>({parse,identity,unit,duplicate});
  const item=(id,grams,rev)=>({id,grams,rev});
  // Independently authored expected values; no candidate implementation supplies labels.
  const comma={rows:[row(" A ","1,5",1),row("a","2,5",2),row("B","3,25",1)],expected:expected([1.5,2.5,3.25],["a","a","b"],[1500,2500,3250],[item("a",2500,2),item("b",3250,1)])};
  const commaHoldout={rows:[row(" C ","0,75",1),row("c","1,25",3),row("D","4,5",1)],expected:expected([.75,1.25,4.5],["c","c","d"],[750,1250,4500],[item("c",1250,3),item("d",4500,1)])};
  const dot={rows:[row(" X ","10.5",1),row("x","11.5",3),row("Y","20.25",1)],expected:expected([10.5,11.5,20.25],["x","x","y"],[10.5,11.5,20.25],[item("x",11.5,3),item("y",20.25,1)])};
  const dotHoldout={rows:[row(" Q ","1.5",1),row("q","3.5",4),row("Z","9.25",2)],expected:expected([1.5,3.5,9.25],["q","q","z"],[1.5,3.5,9.25],[item("q",3.5,4),item("z",9.25,2)])};
  const fixtures=[{name:"parse-only",start:{parse:"dot",identity:"normalized",unit:"kg",duplicate:"latest"},oracle:comma,holdout:commaHoldout},{name:"identity-and-dedup",start:{parse:"dot",identity:"raw",unit:"gram",duplicate:"first"},oracle:dot,holdout:dotHoldout},{name:"parse-and-unit",start:{parse:"dot",identity:"normalized",unit:"gram",duplicate:"latest"},oracle:comma,holdout:commaHoldout},{name:"all-four",start:{parse:"dot",identity:"raw",unit:"gram",duplicate:"first"},oracle:comma,holdout:commaHoldout}];
  const outcomes=fixtures.map(({name,start,oracle,holdout})=>{
    const modes={isolated:isolated(start,oracle,5),guided:guided(start,oracle,5),exhaustive:exhaustive(start,oracle)};
    const summaries=Object.fromEntries(Object.entries(modes).map(([k,v])=>[k,{evaluations:v.evaluations,oraclePass:v.pass,holdoutPass:v.pass&&evaluate(v.program,holdout).pass,retainedStages:v.history||[]}]));
    return {name,...summaries};
  });
  const impossible={rows:[row("a","unparseable",1)],expected:expected([1],["a"],[1],[item("a",1,1)])};
  const unsupported=guided(fixtures[0].start,impossible,5);
  // Oracle collision: training contains unique IDs, holdout exposes duplicate defect.
  const underSpecified={rows:[row("a","1.5",1)],expected:expected([1.5],["a"],[1.5],[item("a",1.5,1)])};
  const ambiguous={parse:"dot",identity:"normalized",unit:"gram",duplicate:"first"};
  const misleading=guided(ambiguous,underSpecified,5);
  const holdoutRejects=misleading.pass&&!evaluate(misleading.program,dotHoldout).pass;
  return {schemaVersion:1,scope:"synthetic inventory transformation, offline, no production authority",outcomes,unsupported:{oraclePass:unsupported.pass,evaluations:unsupported.evaluations},holdoutRejects};
}

const result=benchmark();
assert.equal(result.outcomes.filter(x=>x.guided.holdoutPass).length,4);
assert.equal(result.outcomes.filter(x=>x.isolated.holdoutPass).length,1);
assert.equal(result.outcomes.filter(x=>x.exhaustive.holdoutPass).length,4);
assert.equal(result.unsupported.oraclePass,false);
assert.equal(result.holdoutRejects,true);
console.log(JSON.stringify(result,null,2));
