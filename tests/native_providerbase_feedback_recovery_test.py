#!/usr/bin/env python3
"""Completed native ProviderBase feedback must be source-attested and idempotent."""
import copy,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import recover_qualified_providerbase_native_feedback as mod
req=mod.load(ROOT/".github/triggers/brain-providerbase-native-recovery.json")
q=mod.load(ROOT/"automation/provider-remat-qualified-candidates.json")
assert mod.validate(req,q,None)["runId"]==49404651884
for key,v in (("authority","production"),("runId",0),("candidateJsSha256","0"*64),
              ("publishedBaselineJsSha256","0"*64),
              ("publicationAuthority",True)):
 try:mod.validate({**req,key:v},q,None)
 except ValueError:pass
 else:raise AssertionError("untrusted recovery accepted "+key)
with tempfile.TemporaryDirectory() as td:
 root=Path(td)
 request=root/"req.json";request.write_text(json.dumps(req),encoding="utf-8")
 qual=root/"qual.json";qual.write_text(json.dumps(q),encoding="utf-8")
 history=root/"history.json";output=root/"output.txt"
 seen=[]
 def fake(url,token,data=None):
  seen.append((url,data))
  if data is not None:
   assert data["inputs"]=={"candidate_run_id":"49404651884","candidate_source_sha":req["eventHeadSha"]}
   return {}
  if url.endswith("/actions/runs/49404651884"):
   return {"id":49404651884,"name":"NATIVE - Device Corpus Tests","event":"push",
    "status":"completed","conclusion":"failure","head_sha":req["eventHeadSha"],
    "head_repository":{"full_name":"niakw/NiakVIO"}}
  return {"artifacts":[{"name":"native-candidate-tv-mugiwarastream-health-anime-95479-s1e1-49404651884",
    "expired":False,"size_in_bytes":8346954}]}
 old=mod.api;mod.api=fake
 try:
  assert mod.run("niakw/NiakVIO",request,qual,history,"TEST",output)
  assert len(seen)==3 and output.read_text(encoding="utf-8")=="dispatched=true\n"
  # A syntactically valid but unrelated fixture is rejected by the attested
  # native artifact name, not by the source-only registry (no fixture field).
  request.write_text(json.dumps({**req,"fixture":"other-work"}),encoding="utf-8")
  try:mod.run("niakw/NiakVIO",request,qual,history,"TEST",output)
  except ValueError:pass
  else:raise AssertionError("wrong fixture accepted without native artifact")
  request.write_text(json.dumps(req),encoding="utf-8")
  # A valid-shaped but false event HEAD is rejected against GitHub's exact
  # immutable run HEAD, not against a source registry without event-head data.
  request.write_text(json.dumps({**req,"eventHeadSha":"0"*40}),encoding="utf-8")
  try:mod.run("niakw/NiakVIO",request,qual,history,"TEST",output)
  except ValueError:pass
  else:raise AssertionError("event HEAD mismatch accepted")
  request.write_text(json.dumps(req),encoding="utf-8")
  assert len(seen)==6
  history.write_text(json.dumps({"schemaVersion":1,"authority":
   "native-providerbase-qualified-candidate-diagnostic-only","publicationAuthority":False,
   "nativePlaybackAuthority":False,"providerMutationAuthority":False,
   "rows":[{"nativeRunId":"49404651884","provider":req["provider"],
     "candidateJsSha256":req["candidateJsSha256"],"nativeFixture":req["fixture"],
     "functionalRepairCertified":False}]}),encoding="utf-8")
  assert mod.run("niakw/NiakVIO",request,qual,history,"TEST",output) is False
  assert len(seen)==6
 finally:mod.api=old
workflow=(ROOT/".github/workflows/brain-android-tv-emulator-feedback.yml").read_text(encoding="utf-8")
assert "Recover source-qualified ProviderBase native diagnosis without media replay" in workflow
assert "steps.qualified.outputs.dispatched != 'true'" in workflow
print("NATIVE_PROVIDERBASE_FEEDBACK_RECOVERY_OK completed_run_attested=true media_replay=false native_certified=0")
