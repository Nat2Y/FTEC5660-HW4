# Final assignment review

All four initial findings are resolved. No remaining blocking requirement conflicts or confirmed implementation defects were found in this review.

| Finding | Resolution and verification |
|---|---|
| Company extraction fails for of/for phrasing | Added grammatical slots; regressions verify known and unknown companies; original generator answers the rewritten questions correctly. |
| CFO/CEO causes false rejection | Acronyms are normalized consistently in queries and document tokens; evidence and live-answer checks pass. |
| Ablation rows combine changes | Ten stages separate chunking, headers, normalization, metric queries, filtering, reranking, comparison selection and abstention. Tests verify identical chunk bodies across the header transition and final-version equivalence. |
| Reflection misses original prompts | Rewritten from the student's own stated views; the previous engineering-iteration and RSI discussion is removed. |

## Technical and submission requirements

Only the permitted student region changes. The provided model, generator, loader and scoring code remains byte-for-byte unchanged. Parsing and retrieval use no LLM calls, embeddings, vector stores, external data or hard-coded answers. The index is rebuilt from the supplied corpus. All 40 documents pass metadata/length/probe checks, all 12 tables receive full scores, returned chunks are original objects and the five-chunk limit holds. The official 60-question evaluation and all 48 regression cases pass. Four previously failing paraphrases also pass actual-generator evaluation.

Task 5 is in the README's required section, with pipeline diagram, description, independently controlled ablations, real results and error analysis. The local API key is in ignored `.env` with mode 600 and is absent from the files selected for submission. No virtual environment or prebuilt index is submitted.

## Reflection coverage of all seven prompts

1. Openness to meaningful work spanning research, agents and full-stack implementation.
2. Continuing ambition to understand technology, products, business and society and solve real problems end to end.
3. Charitable contributions to people whose needs are not automatically met by technological progress.
4. Willingness to keep studying papers and understanding applications even with agent assistance.
5. Sustained curiosity and the ability to apply current technology to business needs.
6. No fixed self-definition; clear conscience and responsibility for positive and negative effects, judging deeds over intentions.
7. Starting tomorrow: read new papers and reproduce/explore ideas against actual problems.

The two-page PDF was visually checked and linked from README. Known limits of rule-based parsing and lexical answerability checks are stated in the report; public-set results are not claimed as held-out accuracy. Earlier review evidence is retained under `history/` and clearly marked as superseded.
