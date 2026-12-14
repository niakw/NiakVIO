#!/usr/bin/env python3
"""Source-qualified ProviderBase native evidence, strict provenance and no fake promotion."""
import base64
import copy
import json
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from ingest_qualified_providerbase_native_candidate import validate_qualification,evidence,persist

SRC="7e768e2e3779eccc597e529d8435db8db3626e7b"
RUN="49404651884"
provider="mugiwarastream"
fixture="health-anime-95479-s1e1"
q=json.loads((ROOT/"automation/provider-remat-qualified-candidates.json").read_text(encoding="utf-8"))
row=next(x for x in q["rows"] if x["providerId"]==provider)
candidate=row["candidateJsSha256"]
baseline=row["publishedBaselineSha256"]
proof={
 "schemaVersion":1,"provider":provider,"sourceNiakvioSha":SRC,
 "publishedBaselineJsSha256":baseline,"candidateJsSha256":candidate,
 "generatedByBrain":False,"generatedByProviderBase":True,
 "candidateByteChanged":True,"officialTvTestAssetByteMatched":True,
 "productionPlaybackVerified":False,"publicationAllowed":False,
 "candidateSourceFamily":"","candidateSourceFixture":"",
 "candidateSourceEvidence":"","candidateSourceSha256":"",
 "nativeTargetFixture":"","familyPriorRevalidationRequired":False,
 "requiredCoreMarker":"","brainExperimentFingerprint":"","brainExperimentType":""
}
assert validate_qualification(proof,q,SRC)["sourceRunId"]=="49404157057"
def reject(pr,qual=q):
 try:validate_qualification(pr,qual,SRC)
 except ValueError:return
 raise AssertionError("unqualified candidate acquired attribution")
for key,value in (
 ("generatedByBrain",True),("candidateByteChanged",False),
 ("officialTvTestAssetByteMatched",False),("productionPlaybackVerified",True),
 ("publicationAllowed",True),("candidateJsSha256",baseline),
 ("publishedBaselineJsSha256",candidate),("candidateSourceFamily","anime"),
 ("familyPriorRevalidationRequired",True),("requiredCoreMarker","other"),
 ("sourceNiakvioSha","0"*40)):
 reject({**proof,key:value})
for key,value in (
 ("publicationAuthority",True),("nativePlaybackAuthority",True),
 ("rowCount",q["rowCount"]+1)):
 qq=copy.deepcopy(q);qq[key]=value;reject(proof,qq)
qq=copy.deepcopy(q);qq["rows"][0]["candidateJsSha256"]="0"*64;reject(proof,qq)
b64=base64.b64encode(provider.encode()).decode().rstrip("=")
lines=[
 f"FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture={fixture} provider64={b64} code_sha256={baseline} metadata_match=true",
 f"FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv provider64={b64} sha256={candidate} matched=true runtime=official_plugin_manager production_playback_authority=false",
 f"FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv provider64={b64} sha256={candidate} count=2 runtime=official_plugin_manager authority=diagnostic_only",
 f"FIELD_NATIVE_CANDIDATE_RESTORED client=tv provider64={b64} exact_previous_state=true diagnostic_only=true",
 f"FIELD_NATIVE_RESULT client=tv fixture={fixture} provider64={b64} count=2",
 f"FIELD_NATIVE_PLAYER client=tv fixture={fixture} provider64={b64} index=0 state=ready engine=nuvio-tv-production production_surface=true diagnostic_played=true video_width=1920 video_height=1080",
 f"FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider={provider} fixture={fixture} client=tv complete=false blocking_stage=node_native_stream_hash_unmatched",
 "Cookie=SECRET_TOKEN", "https://cdn.invalid/file.m3u8?SECRET"
]
with tempfile.TemporaryDirectory() as td:
 a=Path(td)/"candidate";a.mkdir()
 (a/"native-candidate-remat-proof.json").write_text(json.dumps(proof),encoding="utf-8")
 logfile=a/f"tv-native-corpus-{fixture}.log"
 logfile.write_text("\n".join(lines)+"\n",encoding="utf-8")
 item=evidence(a,q,SRC,RUN)
 assert item["candidateExecutionAttested"] is True,item
 assert item["candidateReportedStreamCount"]==2
 assert item["officialPlayerReadyObserved"] is True
 assert item["nativeIdentityBlockingStage"]=="node_native_stream_hash_unmatched"
 assert item["nativeWorkIdentityCertified"] is False
 assert item["functionalRepairCertified"] is False
 assert item["publicationAllowed"] is False
 ledger=Path(td)/"persisted.json"
 persist(a,ledger,q,SRC,RUN)
 persist(a,ledger,q,SRC,RUN)
 saved=ledger.read_text(encoding="utf-8")
 assert len(json.loads(saved)["rows"])==1
 assert all(x not in saved for x in ("SECRET_TOKEN","cdn.invalid","file.m3u8"))
 logfile.write_text("\n".join(x.replace("count=2","count=0") if "FIELD_NATIVE_RESULT client=tv" in x else x for x in lines),encoding="utf-8")
 try:persist(a,ledger,q,SRC,RUN)
 except ValueError:pass
 else:raise AssertionError("contradictory candidate/native stream counts persisted")
print("NATIVE_PROVIDERBASE_QUALIFIED_FEEDBACK_OK streams=2 ready=true certified=0")
