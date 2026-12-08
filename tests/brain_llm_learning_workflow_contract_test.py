#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")

start = workflow.index("- name: Checkout private NiakVIO chat memory read-only")
end = workflow.index("- name: Run adaptive Learning provider queue", start)
llm = workflow[start:end]

assert "\\${" not in llm, "Brain LLM workflow contains escaped GitHub/shell interpolation"
assert "Detect private NiakVIO memory availability" in workflow
assert "brain_llm_private_token.outputs.available == 'true'" in workflow
assert 'if [ -d brain-llm-private/raw/chatgpt-project ]; then' in workflow
for required in (
    "token: ${{ secrets.NIAKVIO_PRIVATE_READ_TOKEN }}",
    "PROVIDER_FILTER: ${{ steps.learning-slot.outputs.provider_filter }}",
    "LLM_NEEDED: ${{ steps.brain_llm_route.outputs.llm_needed }}",
    "LLM_AVAILABLE: ${{ steps.brain_llm_server.outputs.available }}",
    'if [ -n "${PROVIDER_FILTER:-}" ]; then',
    'if [ "${LLM_NEEDED:-false}" != "true" ] || [ "${LLM_AVAILABLE:-false}" = "true" ]; then',
    '"${args[@]}"',
    "NIAKVIO_BRAIN_LLM_GUIDANCE=$GITHUB_WORKSPACE/$final",
    "Prepare Fast-Handoff cached Brain LLM guidance",
    "--negative-memory brain-learning-input/previous.json",
    "--negative-memory automation/brain-repair-memory.json",
    "FAST_MISSING_PROVIDERS: ${{ steps.brain_llm_fast_cache.outputs.missing_providers }}",
    "FIELD_BRAIN_LLM_FAST_CACHE",
    "fallback=cached-or-deterministic",
    "Download and verify official llama.cpp binary when needed",
    "llama-b11140-bin-ubuntu-x64.tar.gz",
    "460c45fa8a9ebc36c9b08e3a15c06dbdbeb312c6308599521c84d9e7f92a268b",
    "sha256sum -c -",
):
    assert required in llm, required

for required in (
    "--llm-batch brain-sandbox/brain-llm/batch.jsonl",
    "g.schemaVersion !== 2",
    "'experiment','experimentFingerprint'",
    '--workers "$model_workers"',
    "model_workers=2",
    "--advisor-only",
    "--advisor-memory brain-learning-input/previous.json",
    "--advisor-family-wave",
    "--max-hypotheses 1",
    "max_tokens=160",
    "max_tokens=512",
    "model_timeout=240",
    "model_workers=1",
    '--max-tokens "$max_tokens"',
    '--timeout-seconds "$model_timeout"',
    "model_ctx=8192",
    "model_ctx=16384",
    "model_parallel=2",
    "model_parallel=1",
    'model_name="qwen2.5-coder-3b"',
    'model_name="qwen2.5-coder-7b"',
    'effective_filter="${PROVIDER_FILTER:-}"',
    'elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then',
    'effective_filter="${FAST_MISSING_PROVIDERS}"',
    "guidance.cached.json",
    "guidance.generated.json",
    "FIELD_BRAIN_LLM_GUIDANCE_FINAL",
    "scripts/publish_brain_learning_memory.sh",
    "scripts/filter_brain_learning_guidance.py",
    "scripts/fill_brain_learning_guidance_gaps.py",
    '--providers "$PROVIDER_FILTER"',
    "skipped=stale-source",
    "git merge-base --is-ancestor",
    "guidance-gap-report.json",
    "Escalate exhausted targeted Learning to Brain architecture FORCE",
    "FIELD_BRAIN_ARCH_FORCE_AUTO_ESCALATION",
    "architecture_force=true",
    "steps.publish-memory.outputs.published == 'true' && needs.experiment.outputs.architecture_force != 'true' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')",
    "architecture_escalated: ${{ steps.architecture-escalation.outputs.escalated }}",
    "needs.publish-learning.outputs.architecture_escalated != 'true'",
    "steps.architecture-escalation.outputs.escalated != 'true'",
    "- name: Upload sanitized learning and proposal state",
    "if: ${{ always() }}",
    "brain-learning-output/brain-architecture-proposal.json",
    "brain-learning-output/brain-architecture-force-report.json",
    "if-no-files-found: warn",
):
    assert required in workflow, required

merge_script=(ROOT/"scripts/merge_brain_llm_guidance_memory.py").read_text(encoding="utf-8")
assert "FIELD_BRAIN_GUIDANCE_MEMORY_MERGE" in merge_script
negative_filter_script=(ROOT/"scripts/filter_brain_learning_guidance.py").read_text(encoding="utf-8")
upload_state = workflow[
    workflow.index("- name: Upload sanitized learning and proposal state"):
    workflow.index("  publish-learning:")
]
assert "brain-learning-input/previous.json" in upload_state, (
    "three-way memory publish needs the exact restored base snapshot in the artifact"
)
assert "FIELD_BRAIN_LEARNING_GUIDANCE_NEGATIVE_FILTER" in negative_filter_script
gap_fill_script=(ROOT/"scripts/fill_brain_learning_guidance_gaps.py").read_text(encoding="utf-8")
assert "FIELD_BRAIN_LEARNING_GUIDANCE_GAP_FILL" in gap_fill_script
assert '--memory brain-learning-input/previous.json' in workflow
assert '--memory automation/brain-repair-memory.json' in workflow
assert 'action="append"' in gap_fill_script
assert "merge_memory_payloads" in gap_fill_script

cross_day=workflow[
    workflow.index("- name: Build sanitized cross-day Brain state"):
    workflow.index("- name: Materialize validated repair proposal as artifact only")
]
for required in (
    "FAST_HANDOFF_PROVIDER_FILTER: ${{ steps.learning-slot.outputs.provider_filter }}",
    "const providerFilter=String(process.env.FAST_HANDOFF_PROVIDER_FILTER||'').trim();",
    "if (!providerFilter && (nativeSummary.providerLearningFailures||0)>0 && !hasNativeProposal)",
    "FIELD_BRAIN_NATIVE_READER_PROPOSAL_SCOPE",
    "native reader repair memory was not preserved across Brain sandbox learning",
    "Nuvio vendor-wait evidence escaped into provider mutation/deep retry",
):
    assert required in cross_day, required

assert "key: llama-cpp-b11140-ubuntu-x64" not in llm, "executable llama.cpp binary must not be restored from actions/cache"

# November 8 real FORCE failure (Learning 42467678058): a release CDN 504
# left LLM_AVAILABLE=false and prevented architecture materialization. The
# alternate path must use the SAME official release asset and exact pinned
# digest. A metadata JSON body or corrupted download must fail closed.
download_step = llm[
    llm.index("- name: Download and verify official llama.cpp binary when needed"):
    llm.index("- uses: actions/cache@", llm.index("- name: Download and verify official llama.cpp binary when needed"))
]
assert "continue-on-error: true" in download_step
assert "https://github.com/ggml-org/llama.cpp/releases/download/b11140/llama-b11140-bin-ubuntu-x64.tar.gz" in download_step
assert "https://api.github.com/repos/ggml-org/llama.cpp/releases/assets/584287303" in download_step
assert "Accept: application/octet-stream" in download_step
assert "rm -f \"$archive\"" in download_step, "old partial bytes must be discarded before fallback"
assert "expected_sha='460c45fa8a9ebc36c9b08e3a15c06dbdbeb312c6308599521c84d9e7f92a268b'" in download_step
assert download_step.index('sha256sum -c -') < download_step.index('tar -xzf "$archive"')
assert "FIELD_BRAIN_LLAMA_PREBUILT verified_sha256=true" in download_step
assert "actions/cache@" not in download_step, "never cache an unverified executable release"

arch = workflow[workflow.index("- name: Open or refresh Brain architecture PR"):]
assert "git add -A" not in arch, "architecture PR must not stage transient Learning outputs"
assert "git add engine_v2/learning/architecture-proposal.json engine_v2/learning/architecture-proposal.md" in arch
assert "git add engine_v2/config/brain-policy.json" in arch
assert 'subprocess.run(["git", "add", "--", *report["changedFiles"]], check=True)' in arch
assert "--export-patch brain-learning-output/brain-architecture-force.patch" in workflow
assert "git add scripts/brain_layers tests engine_v2/scripts engine_v2/config .github/workflows" not in arch

print("Brain LLM Learning workflow interpolation contract passed")

assert 'FIELD_BRAIN_LLM_TARGETED_BUDGET' in workflow
assert 'model_timeout=45' in workflow
targeted_budget = workflow[workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'):workflow.index("          fi", workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'))]
assert 'model_workers=2' in targeted_budget
# Targeted first-pass Qwen JSON needs ~225 tokens in real Learning runs.
# Retain 160 for unrelated throughput; avoid a guaranteed 160->320 retry.
assert 'model_timeout=105' in targeted_budget
assert 'max_tokens=320' in targeted_budget
assert 'max_tokens=160' not in targeted_budget
assert 'max_tokens=256' not in targeted_budget

# Fast-Handoff advisor work must reduce to repair-family oracles before LLM calls.
pre_route_call=workflow.split("args=(python brain-llm/scripts/route_batch_from_checkout.py",1)[1].split('"${args[@]}"',1)[0]
assert "--mode brain" in pre_route_call
assert "--advisor-only" in pre_route_call
assert "--advisor-memory brain-learning-input/previous.json" in pre_route_call
planner_call=workflow.split("args=(python brain-llm/scripts/plan_batch_from_checkout.py",1)[1].split('"${args[@]}"',1)[0]
assert "--mode brain" in planner_call
assert "--advisor-only" in planner_call
assert "--advisor-memory brain-learning-input/previous.json" in planner_call
assert "--advisor-family-wave" in planner_call
