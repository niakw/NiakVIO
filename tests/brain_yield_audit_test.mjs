import assert from "node:assert/strict";
import { buildAudit, auditLearning, auditCensus } from "../scripts/audit_brain_yield.mjs";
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
// Latest summary format distinguishes carried evidence from fresh verification.
const summary={statusCounts:{"FULL OK":5,"NO PROOF":94},providerCount:99,fullOkCount:5,
 verifiedProviderCount:0,carriedOperationalProviderCount:5};
const current=auditCensus(summary);
assert.equal(current.total,99);
assert.equal(current.fullOk,5);
assert.equal(current.verifiedProviderCount,0);
assert.equal(current.carriedOperationalProviderCount,5);
assert.equal(report.census.verifiedProviderCount,null);
assert.equal(report.census.carriedOperationalProviderCount,null);
assert.throws(()=>auditCensus({...summary,providerCount:100}));
assert.throws(()=>auditCensus({...summary,fullOkCount:6}));
assert.throws(()=>auditCensus({...summary,verifiedProviderCount:-1}));
assert.throws(()=>auditCensus({...summary,carriedOperationalProviderCount:100}));
assert.throws(()=>auditCensus({statusCounts:[]}));
assert.throws(()=>auditCensus({counts:{"FULL OK":Number.MAX_SAFE_INTEGER,"NO PROOF":1}}));
assert.equal(auditCensus({statusCounts:{"FULL OK":5}}).verifiedProviderCount,null);
console.log("Brain yield audit synthetic accounting contract passed");
