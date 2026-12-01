# Final validation record

## Scope and regression fixes

The five required functions and their helpers remain entirely above the provided-code boundary. Review identified two reproducible retrieval defects: `of`/`for` company phrasing returned no entity, and unnormalized CFO/CEO abbreviations depressed metric coverage. Added cases reproduced **8 failures / 38 passes before the fixes**. The parser now supports the grammatical slots, and lexical normalization expands acronyms consistently in queries and documents.

## Verification

- `python -m pytest test_hw4.py -q`: **48 passed in 4.49 seconds**, including all public contracts, independent synthetic inputs, the new regression cases, an invariant that the header ablation preserves chunk bodies/boundaries, and equivalence of V9 to the submission retriever. See `tests_final.log`.
- `python hw4.py --data-folder public_test`: **60/60 answers correct, 75/75 automatic public points**, 7.3 seconds. Zero student-side LLM calls; 46 calls to the unchanged generator. See `final_run.log` and root `results.csv`.
- Four formerly failing natural-language paraphrases were also tested with the actual fixed generator: **4/4 correct** with the required evidence present. See `paraphrase_results.json`.
- Ten independent cumulative ablations completed: B0 plus V1-V9, with only one component enabled per transition. See `ablation/summary.json` and all corresponding CSV files.
- Provided code is byte-for-byte identical to the upstream version. `integrity.json` records hashes.
- `.env` is local, mode 600, ignored by Git, and excluded from submission. The configured key was checked against all prospective submission files; no copies were found.

No CI coverage threshold is configured, so no coverage percentage is claimed. The regression suite was checked for real assertions; failing cases were repaired through implementation changes rather than weakened tests.

## Reflection and report

Task 5 stays in the README's required `Homework 4 solution` section, with pipeline diagram, implementation description, independently controlled ablations, measured results and error analysis. The Task 6 PDF and editable text now reflect the student's stated views and address all seven prompts. The PDF has two visually checked pages and the README links to it. Earlier superseded evidence is explicitly separated in `history/`.

## Final clean-environment check

A fresh local clone with the final candidate files applied was tested in a newly created Python 3.12 environment, with requirements installed independently. No virtual environment, API-key file or index was copied. The key was loaded at execution time from the ignored local configuration. All **48 tests passed** and the unchanged official runner again scored **75/75 with 60/60 correct answers**. See `fresh_pytest.log`, `fresh_runner.log` and `fresh_results.csv`.
