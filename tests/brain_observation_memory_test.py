#!/usr/bin/env python3
from copy import deepcopy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from brain_observation_memory import merge_observation_fields, observation_timestamp

old={"lastOutcome":"rejected","lastReason":"A","lastSeenAt":"2026-11-28T08:00:00Z","lastObservedAt":"2026-11-28T08:00:00Z","causalExerciseObserved":True,"lastExecutionEvidence":{"x":1},"networkExecutionSummary":{"x":2}}
generation={"lastOutcome":"not_generated","lastSeenAt":"2026-11-28T12:00:00Z","causalExerciseObserved":False,"lastExecutionEvidence":{},"networkExecutionSummary":{}}
new={**old,"lastOutcome":"executed_inconclusive","lastReason":"B","lastObservedAt":"2026-11-28T10:00:00+01:00","lastSeenAt":"2026-11-28T10:00:00+01:00","lastExecutionEvidence":{"x":3},"causalExerciseObserved":False}
for start, incoming, start_exec, incoming_exec in ((old,generation,True,False),(generation,old,False,True)):
    current=deepcopy(start)
    merge_observation_fields(current,incoming,prior_executed=start_exec,incoming_executed=incoming_exec)
    assert current["lastOutcome"]=="rejected" and current["lastExecutionEvidence"]=={"x":1}
    assert current["lastObservedAt"]==old["lastObservedAt"] and current["lastSeenAt"]==generation["lastSeenAt"]
    assert current["causalExerciseObserved"] is True
for start,incoming in ((old,new),(new,old)):
    current=deepcopy(start)
    merge_observation_fields(current,incoming,prior_executed=True,incoming_executed=True)
    assert current==new,(current,new)
current=deepcopy(new)
merge_observation_fields(current,{**old,"lastObservedAt":"bad"},prior_executed=True,incoming_executed=True)
assert current==new
current=deepcopy(old)
no_detail={k:v for k,v in new.items() if k not in {"lastExecutionEvidence","networkExecutionSummary"}}
merge_observation_fields(current,no_detail,prior_executed=True,incoming_executed=True)
assert "lastExecutionEvidence" not in current and "networkExecutionSummary" not in current
assert observation_timestamp("2026-11-28T10:00:00") is None
print("Observation merge cases passed")
