# FTEC5660-HW4

A lexical RAG retriever for company annual reports, earnings calls and broker research. The five student functions and their helpers are implemented in `hw4.py`; all provided code below the boundary is unchanged.

## Run

Python 3.10+ is required; this submission was tested with Python 3.12.14.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env to set your own DEEPSEEK_API_KEY.
python hw4.py --data-folder public_test
```

The only model used is the provided `deepseek-v4-flash` generator. Parsing, indexing, query analysis and retrieval use no model calls, embeddings, vector store, network data or precomputed index. No API key is included. `requirements-lock.txt` is an optional snapshot of the complete tested Python 3.12 environment, including test dependencies; the standard installation uses `requirements.txt`.

Run the offline regression suite and the live ablation study:

```bash
pip install -r requirements-dev.txt
python -m pytest test_hw4.py -q
python ablation.py --data-folder public_test --output-dir artifacts/ablation
```

`python ablation.py --offline --output-dir artifacts/offline` evaluates retrieval without model calls and deliberately leaves answer accuracy unset. Use a separate output directory so offline diagnostics do not replace the submitted live experiment. `--variants B0 V9` runs selected configurations. Each configuration rebuilds its own index from the given corpus. Gold answers are used only by evaluation code, never by the five student functions or retrieval helpers.

## Homework 4 solution

### Pipeline

```mermaid
flowchart TD
    A[HTML documents] --> B[Read company, reporting year and document type from cover]
    B --> C[Preserve table captions, row labels, column headers and values]
    C --> D[Split sections, paragraphs and whole table rows into chunks of at most 1500 characters]
    D --> E[BM25 index with normalized lexical tokens]
    Q[Question] --> P[Parse all target companies, question year and document type]
    P --> F[Route to matching companies, document types and covered years]
    E --> F
    F --> R[Rank by BM25, metric coverage and source fields]
    R --> S[Reserve evidence for every company in a comparison]
    S --> T{Sufficient metric evidence for every company?}
    T -->|Yes| U[At most five original chunks]
    T -->|No| V[Empty list: NOT_FOUND]
    U --> W[Unchanged provided generator]
```

The parser reads the document's subject from its `h1` and its reporting year from the cover, rather than the publication date or the broker's name. Tables become captioned lines in which every original cell value remains associated with its row and column. Chunks follow section boundaries and groups of complete table rows; longer narrative text is split at spaces, and every chunk carries source, company, fiscal year, document type, section and content-kind metadata. BM25 uses lowercase lexical tokens, a small stop-word list and generic financial aliases such as headcount/people/employees and borrowing/borrowings. Query parsing uses grammatical slots to recover complete company names, including names absent from the corpus. Retrieval filters by canonical company identity and document type; annual-report numeric questions may use the current or prior-year column, whereas officer and auditor questions require the requested report year. Forecasts may be answered by an earlier research report that explicitly mentions the forecast year. Candidates are ranked by BM25 plus metric-token coverage and table/report-year preferences, with a penalty for peer-valuation sections. Comparisons receive chunks in round-robin company order. Finally, absent companies, unavailable years, or insufficient metric coverage cause an empty result. This keeps the generator's limited context focused while preserving the original documentary evidence.

### Design details

- **Table text:** captions retain units; numbers, punctuation and parentheses are not reformatted. Multi-column headers are expanded. Rows exceeding 400 characters are emitted as individual labelled values. Structural table section rows remain readable.
- **Chunk size:** narrative/table buffers target about 1,000 characters before headers, with a strict final 1,500-character cap. Long tables repeat their caption in each group. Short headers contain only the source company's name and original section title.
- **Entity handling:** canonical matching removes case, punctuation and legal suffixes. It does not fuzzy-match an unknown company to a similarly named known company. The question parser does not depend on a hard-coded company list.
- **Question year:** `parse_query` returns the year in the question. Document selection separately checks the report's temporal coverage; it never rewrites FY2023 into FY2024 or FY2026 into FY2025.
- **Ranking:** the score is BM25 plus `6 × metric coverage`, plus 2 for a table chunk, plus 1 for the requested report year, minus 6 for a peer section. These are simple deterministic heuristics, not learned weights.
- **Abstention:** for each requested company, at least one of its five best candidates must contain at least 80% of the normalized metric terms. Company names and generic question wording are excluded from these terms. The final five chunks are selected from the original indexed `Document` objects.

### Ablation study

All ten configurations were run on the same public set: 40 documents, 46 answerable questions and 14 unanswerable questions. Every live configuration uses the unchanged generator. B0 uses BeautifulSoup `get_text`, `RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150)`, required metadata, whitespace/lowercase BM25 over the whole corpus, top five, and no query parsing or abstention. The successive changes are isolated as follows:

- V1 changes table serialization only.
- V2 switches to section-aware chunking, without the optional company/section prefix.
- V3 adds that prefix to the exact same chunks; boundaries, body text and metadata remain unchanged. A regression test verifies this pairing.
- V4 changes lexical tokenization only.
- V5 parses the question and extracts metric terms for the BM25 query; retrieval still searches the entire corpus.
- V6 adds company, document-type and temporal filtering, leaving V5 query processing unchanged.
- V7 adds the deterministic field/coverage reranker.
- V8 changes selection to per-company round-robin.
- V9 adds the explicit evidence sufficiency check.

| Version | Component changed | Recall@5 | Answer accuracy | Answerable kept | Unanswerable rejected | Runtime (s) |
|---|---|---:|---:|---:|---:|---:|
| B0 | Naive baseline | 36.96% | 50.00% | 100.00% | 0.00% | 10.07 |
| V1 | Serialize HTML tables | 26.09% | 43.33% | 100.00% | 0.00% | 8.29 |
| V2 | Section-aware chunking without contextual headers | 21.74% | 40.00% | 100.00% | 0.00% | 6.22 |
| V3 | Add contextual chunk headers | 78.26% | 81.67% | 100.00% | 0.00% | 7.35 |
| V4 | Normalize lexical tokens | 71.74% | 73.33% | 100.00% | 0.00% | 6.72 |
| V5 | Parse queries and extract metric terms | 23.91% | 41.67% | 100.00% | 0.00% | 8.21 |
| V6 | Filter by company, document type and covered year | 100.00% | 100.00% | 100.00% | 71.43% | 6.27 |
| V7 | Rerank by metric coverage and source fields | 100.00% | 100.00% | 100.00% | 71.43% | 5.65 |
| V8 | Reserve evidence per comparison company | 100.00% | 100.00% | 100.00% | 71.43% | 6.25 |
| V9 | Abstain on missing entities, years or metrics | 100.00% | 100.00% | 100.00% | 100.00% | 7.03 |

The current results are in `artifacts/ablation/B0_results.csv` through `V9_results.csv`, with corresponding JSON summaries. `artifacts/ablation/summary.json` is the source of this table. Root `results.csv` and `artifacts/final_run.log` are from the official runner. V9 uses exactly the submission's retrieval logic, which is checked by an identity-based regression test. Earlier development results are retained under `artifacts/history/` and are not used in this table.

**Analysis.** Table serialization alone reduced recall from 36.96% to 26.09%. Keeping row/column relationships improves the representation, but also changes chunk lengths and term statistics under the same naive global ranking. Section-aware splitting without contextual headers then reduced recall to 21.74%. Adding company/section headers to those exact chunks raised recall to 78.26% and accuracy to 81.67%, demonstrating the contribution of the headers separately from the split policy. Token normalization reduced recall to 71.74% and accuracy to 73.33%. Removing year tokens and normalizing terms did not help global retrieval on its own.

Extracting metric-only queries before routing caused a further recall drop to 23.91%: the query no longer identifies the company to global BM25, so matching metric passages from other companies can dominate. Adding metadata filtering in V6 raised recall and accuracy to 100%. This isolates the effect of candidate routing while keeping the metric query fixed. It also shows why these components interact: query simplification is useful only when another component preserves the entity and temporal constraints.

V7 reranking and V8 balanced selection produced no additional public accuracy or recall gain after V6 reached the ceiling. The synthetic comparison test establishes the narrower property that evidence from both companies survives when one company has eight similar candidate chunks and the other has one. It does not establish an unseen-data accuracy improvement. V9 raised explicit rejection from 10/14 to 14/14 and reduced generator calls from 50 to 46, without changing final accuracy. V6 already rejected unknown entities and unavailable years through empty filtered candidate sets; the final check additionally handles missing metrics.

### Error analysis

1. **Incomplete comparisons:** B0 misses q021. Its source list contains Robotics reports but not the Payments annual reports, so it cannot supply both facts. Company routing and balanced selection address this mechanism.
2. **Entity confusion:** V4 answers q044 with a number for the absent Orchid Bay Resorts using documents about Orchid Bay Hotels. Full company matching in V6 prevents this substitution.
3. **Retrieval hits are not sufficient:** V3 hits the labelled evidence for q035 but the generator returns `NOT_FOUND`. The context includes several research reports. Context ambiguity is a plausible explanation; the CSV does not establish the model's internal reasoning. V6 restricts the company and document type and answers correctly.
4. **Missing metrics:** V6-V8 return chunks for q019/q025/q033/q039, but the fixed generator returns `NOT_FOUND`. V9 returns `[]` for these cases itself, as Task 3 requires.
5. **Paraphrases found during review:** `revenue of Company` initially lost the company entity, and `CFO`/`CEO` remained unmatched metric tokens after expansion. The final code adds grammatical `of`/`for` slots and normalizes abbreviations and full titles to the same tokens. Regression cases and four real generator checks verify these corrections, including a similarly named unknown company that must remain rejected.

The final public set has no remaining answer errors. It was also used for development, so no held-out accuracy is claimed. The parser remains rule-based and the 80% metric-token threshold is a heuristic: further grammatical forms or semantic paraphrases can still require additional handling. No company names, filenames, questions or gold answers are hard-coded in the submission implementation.

### Validation

The current official runner reports **75.00/75** automatic public points: tables 8/8, chunking 7/7, valid retrieval 5/5, query parsing 10/10, recall 15/15, abstention 10/10 and answer accuracy 20/20. It builds 1,165 chunks and answers **60/60** questions correctly in **7.3 seconds**, using zero student-side model calls and 46 generator calls. Its price constants estimate USD 0.0084; this is an estimate rather than a billing statement. The manually graded report and reflection are outside these 75 points.

The offline suite has **48 passing cases**. Before the fixes, the newly added cases reproduced eight failures; after the fixes, the entire suite passes. Coverage includes all public scoring contracts, synthetic companies/values/years, missing evidence, comparison allocation, abbreviation and grammatical paraphrases, and independent ablation controls. Four previously failing paraphrases also produce correct answers through the original generator; see `artifacts/paraphrase_results.json`. Provided code remains byte-for-byte identical to the upstream source. Full validation and final review records are in `artifacts/validation.md` and `artifacts/final_review.md`.

## Task 6: Reflection

[Read the reflection: Staying Open, Building What Matters (PDF)](output/pdf/reflection.pdf)

The reflection discusses openness to meaningful engineering work, end-to-end problem solving with agents, technology and product understanding, charity, continuous learning, responsibility through actions, and a concrete plan to read and reproduce recent research. The editable text is available in [Markdown](output/pdf/reflection.md).

## Submission

Keep this repository public and submit its GitHub URL on Blackboard. Include `hw4.py`, dependency files, `ablation.py`, tests, this report/reflection and the recorded CSV/JSON experiment evidence. Do not commit `.env`, API keys, virtual environments or index files. Each grading run rebuilds its index from the supplied corpus.
