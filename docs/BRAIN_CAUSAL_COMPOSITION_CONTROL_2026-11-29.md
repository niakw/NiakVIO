# Causal composition — offline experimental control

The current meta-gap implementation varies policies from provider ID and generation; it does not derive each changed parameter from a stage-specific counterexample. Its latest-failure selection is ranked by generation, variant, failure and progress counters, not chronological provenance. These observations are code findings, not proof of the full production root cause.

This independent benchmark uses synthetic inventory records (decimal parsing, identifier normalization, units, duplicate selection), not any provider, media or external service. The candidate space is identical for the three solvers. A single-change baseline and a causal composition solver receive a budget of five oracle evaluations including baseline; the exhaustive reference enumerates the 16 combinations. Each accepted result must pass a separate holdout. The causal solver retains a stage correction only if the earliest failed stage advances; an unsupported parser input must fail and an under-specified training oracle must be rejected by holdout.

| Solver | Cases passing holdout | Oracle evaluations (total) |
|---|---:|---:|
| Isolated single changes | 1/4 | 17 |
| Stage-directed composition | 4/4 | 13 |
| Exhaustive reference | 4/4 | 54 |

Run: `node tests/brain_causal_composition_benchmark.mjs`. The same source functions ran in a JavaScript isolate before publication. The result is a controlled demonstration of a search policy, not a benchmark of the NiakVIO model or provider repair. The fixture oracle supplies clean causal feedback and the option space is small by design. It cannot establish speedup or effectiveness in production, nor invent missing capabilities. Production acceptance, permissions, security and client-proof requirements remain unchanged.

Next architectural qualification: prove that independent observations can identify failed stages, distinguish unknown from failed, and retain only compatible changes with immutable evidence. Evaluate on a separate authorized corpus including interactions, regressions and missing capabilities; compare generated, compiled, applied, executed and accepted counts. Do not infer functional repair from this control experiment.
