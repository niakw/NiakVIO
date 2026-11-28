import assert from "node:assert/strict";
import { buildAudit, auditLearning } from "../scripts/audit_brain_yield.mjs";
const learning={
  "publicationAllowed": false,
  "productionWritesAllowed": false,
  "experimentMemory": {
    "entries": [
      {
        "providerId": "fixture-a",
        "profile": "adaptive_runtime_recovery",
        "signature": "s",
        "parentArtifactSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "strategyImplementationFingerprint": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        "executionObserved": true,
        "lastOutcome": "rejected",
        "attempts": 1
      },
      {
        "providerId": "fixture-a",
        "profile": "adaptive_runtime_recovery",
        "signature": "s",
        "parentArtifactSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "strategyImplementationFingerprint": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        "executionObserved": true,
        "lastOutcome": "rejected",
        "attempts": 2
      },
      {
        "providerId": "fixture-b",
        "profile": "other",
        "signature": "s",
        "executionObserved": true,
        "lastOutcome": "not_generated",
        "attempts": 1
      },
      {
        "providerId": "fixture-c",
        "profile": "other",
        "signature": "s",
        "executionObserved": true,
        "lastOutcome": "exploration_progress_nonpublishable",
        "causalExerciseObserved": true,
        "attempts": 1,
        "lastExecutionEvidence": {
          "identityContradictionsBefore": 0,
          "identityContradictionsAfter": 3
        }
      }
    ]
  }
};
const fast={
  "waves": [
    {
      "causalProgressObserved": true,
      "causalProgressCount": 0
    },
    {
      "causalProgressObserved": true,
      "causalProgressCount": 2
    },
    {
      "causalProgressObserved": false,
      "causalProgressCount": 9
    }
  ],
  "rawLabAcceptedCount": 1,
  "acceptedRepairCount": 0,
  "acceptedProgramCompiledProviders": []
};
const census={
  "counts": {
    "FULL OK": 2,
    "NO PROOF": 3
  },
  "lastRepairAttempt": {
    "acceptedRepairCount": 0
  }
};
const report=buildAudit(learning,fast,census);
assert.equal(report.learning.executedRows,3);
assert.equal(report.learning.declaredAttempts,5);
assert.equal(report.learning.exactKeyRows,2);
assert.equal(report.learning.distinctExactKeys,1);
assert.equal(report.learning.duplicateExactKeyRows,1);
assert.equal(report.learning.identityContradictionIncreaseRows,1);
assert.equal(report.learning.causalExerciseUnknown,2);
assert.equal(report.fast.positiveProgressWaves,1);
assert.equal(report.fast.zeroProgressWaves,1);
assert.equal(report.fast.unknownProgressWaves,1);
assert.equal(report.fast.progressEvents,2);
assert.equal(report.fast.labAcceptedCount,1);
assert.equal(report.fast.acceptedRepairCountReported,0);
assert.equal(report.census.fullOk,2);
assert.equal(report.publicationAuthority,false);
assert.throws(()=>auditLearning({...learning,publicationAllowed:true}));
assert.throws(()=>auditLearning({publicationAllowed:false,productionWritesAllowed:false}));
console.log("Brain yield audit synthetic accounting contract passed");
