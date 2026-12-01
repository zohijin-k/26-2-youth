# Execution

1. Verify remote main and preserve existing clone/evaluation.
2. Real API baseline and failing regression.
3. Minimal required evidence, candidate dates and reuse bridge; independently audit remaining types.
4. Review all source paths, add targeted tests and required CI coverage.
5. Full pytest with passed tmp files released per-test (low disk), sources/ONNX/API/browser.
6. Freeze new independent corpus before inference, evaluate exact source and record all denominators.
7. Commit evidence, independent final review, PR CI, exact-head merge only if safe; verify final main.

Dependencies: no independent inference before source freeze. Regressions used to tune remain regressions. Existing 20GB runner guard remains unchanged; alternate full-suite invocation uses pytest built-in tmp_path_retention_policy=failed and a 6GB runtime stop to avoid accumulating successful temporary files.
