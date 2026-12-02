// Read-only aggregate Brain yield audit. No network, mutations or provider publication.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

function record(x){return x&&typeof x==="object"&&!Array.isArray(x)?x:{}}

function list(x){return Array.isArray(x)?x:[]}

function count(x){return Number.isSafeInteger(x)&&x>=0?x:null}

function sha64(x){return typeof x==="string"&&/^[a-f0-9]{64}$/i.test(x)}

function histogram(values){const m=new Map();for(const v of values){const k=String(v||"unknown");m.set(k,(m.get(k)||0)+1)}return Object.fromEntries([...m].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])))}

function auditLearning(payload){
 const p=record(payload);
 if(p.publicationAllowed!==false||p.productionWritesAllowed!==false||!Array.isArray(p.experimentMemory?.entries))throw Error("Expected explicitly read-only Learning ledger");
 const rows=list(p.experimentMemory.entries).filter(x=>x&&typeof x==="object"&&!Array.isArray(x));
 const executed=rows.filter(x=>x.executionObserved===true&&!["not_generated","profile_unavailable"].includes(x.lastOutcome));
 const bound=executed.filter(x=>sha64(x.parentArtifactSha256)&&sha64(x.strategyImplementationFingerprint)&&typeof x.providerId==="string"&&x.providerId&&typeof x.profile==="string"&&x.profile&&typeof x.signature==="string"&&x.signature);
 const keys=bound.map(x=>JSON.stringify([x.providerId,x.parentArtifactSha256.toLowerCase(),x.strategyImplementationFingerprint.toLowerCase(),x.signature,x.profile,x.experimentVariant??null,x.experimentGeneration??null,x.llmAdvisorExperimentFingerprint||"",x.positiveProgramFingerprint||""]));
 const detail=executed.filter(x=>Object.keys(record(x.lastExecutionEvidence)).length>0);
 const causalTrue=executed.filter(x=>x.causalExerciseObserved===true).length;
 const causalFalse=executed.filter(x=>x.causalExerciseObserved===false).length;
 const identityGain=detail.filter(x=>{const e=x.lastExecutionEvidence;return count(e.identityContradictionsBefore)!==null&&count(e.identityContradictionsAfter)!==null&&e.identityContradictionsAfter>e.identityContradictionsBefore}).length;
 return {generatedAt:typeof p.generatedAt==="string"&&/^[0-9T:+.Z-]{10,40}$/.test(p.generatedAt)?p.generatedAt:null,rows:rows.length,providers:new Set(rows.map(x=>x.providerId).filter(x=>typeof x==="string"&&x)).size,executedRows:executed.length,declaredAttempts:rows.every(x=>count(x.attempts)!==null)?rows.reduce((s,x)=>s+x.attempts,0):null,exactParentRows:executed.filter(x=>sha64(x.parentArtifactSha256)).length,exactImplementationRows:executed.filter(x=>sha64(x.strategyImplementationFingerprint)).length,bothDigestsRows:executed.filter(x=>sha64(x.parentArtifactSha256)&&sha64(x.strategyImplementationFingerprint)).length,exactKeyRows:bound.length,distinctExactKeys:new Set(keys).size,duplicateExactKeyRows:keys.length-new Set(keys).size,detailedOutcomeRows:detail.length,identityContradictionIncreaseRows:identityGain,causalExerciseTrue:causalTrue,causalExerciseFalse:causalFalse,causalExerciseUnknown:executed.length-causalTrue-causalFalse,outcomes:histogram(rows.map(x=>x.lastOutcome)),executedOutcomes:histogram(executed.map(x=>x.lastOutcome)),genericRecoveryExecutedRows:executed.filter(x=>x.profile==="adaptive_runtime_recovery").length,learnedSkillRows:Object.keys(record(p.learnedSkills)).length};
}

function auditFast(payload){
 const p=record(payload);
 if(!Array.isArray(p.waves))throw Error("Expected Fast Repair wave report");
 const waves=p.waves.map(record);
 const audited=waves.filter(x=>x.causalProgressObserved===true&&count(x.causalProgressCount)!==null);
 const positive=audited.filter(x=>x.causalProgressCount>0);
 return {selectedProviderCount:count(p.selectedProviderCount),processedProviderCount:count(p.processedProviderCount),elapsedSeconds:Number.isFinite(p.elapsedSeconds)&&p.elapsedSeconds>=0?p.elapsedSeconds:null,waves:waves.length,auditedWaves:audited.length,positiveProgressWaves:positive.length,zeroProgressWaves:audited.length-positive.length,unknownProgressWaves:waves.length-audited.length,progressEvents:audited.reduce((s,x)=>s+x.causalProgressCount,0),labAcceptedCount:count(p.rawLabAcceptedCount),acceptedRepairCountReported:count(p.acceptedRepairCount),compiledProviderCount:Array.isArray(p.acceptedProgramCompiledProviders)?p.acceptedProgramCompiledProviders.length:null,sourceCensusRunId:/^[0-9]+$/.test(String(p.sourceCensusRunId||""))?String(p.sourceCensusRunId):null};
}

function auditCensus(payload){
 const p=record(payload);
 const source=p.counts??p.statusCounts;
 if(!source||typeof source!=="object"||Array.isArray(source))throw Error("Expected census counts");
 const counts=Object.fromEntries(Object.entries(source).filter(([k,v])=>/^[A-Z /_-]{1,64}$/.test(k)&&count(v)!==null));
 const last=record(p.lastRepairAttempt);
 const total=Object.values(counts).reduce((s,n)=>s+n,0);
 const fullOk=count(counts["FULL OK"]);
 const verified=count(p.verifiedProviderCount);
 const carried=count(p.carriedOperationalProviderCount);
 if(!Number.isSafeInteger(total)||(p.providerCount!=null&&count(p.providerCount)!==total)||
    (p.fullOkCount!=null&&count(p.fullOkCount)!==fullOk)||
    (p.verifiedProviderCount!=null&&(verified===null||verified>total))||
    (p.carriedOperationalProviderCount!=null&&(carried===null||carried>total)))throw Error("Inconsistent census counts");
 return {runId:/^[0-9]+$/.test(String(p.runId||""))?String(p.runId):null,total,counts,fullOk,verifiedProviderCount:verified,carriedOperationalProviderCount:carried,brainQueueCount:Array.isArray(p.brainQueue)?p.brainQueue.length:null,repairQueueCount:Array.isArray(p.repairQueue)?p.repairQueue.length:null,lastRepairRunId:/^[0-9]+$/.test(String(last.runId||""))?String(last.runId):null,lastRepairAcceptedCount:count(last.acceptedRepairCount)};
}

function buildAudit(learning,fast,census){return {schemaVersion:1,role:"read-only-yield-audit",publicationAuthority:false,repairAuthority:false,proofAuthority:false,learning:auditLearning(learning),fast:auditFast(fast),census:auditCensus(census)}}

export { buildAudit, auditLearning, auditFast, auditCensus };
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const args=process.argv.slice(2);
 if(args.length!==3)throw Error("Usage: node scripts/audit_brain_yield.mjs LEARNING_JSON FAST_JSON CENSUS_JSON");
 const report=buildAudit(...args.map(path=>JSON.parse(readFileSync(path,"utf8"))));
 console.log(JSON.stringify(report,null,2));
}
