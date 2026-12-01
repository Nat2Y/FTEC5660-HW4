"""Cumulative, one-component-at-a-time ablations using the unchanged generator.

python ablation.py --data-folder public_test --output-dir artifacts/ablation
python ablation.py --offline  # retrieval diagnostics only; no fabricated accuracy
"""
import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi

import hw4 as h

VARIANTS = [
    ('B0', 'Naive baseline'),
    ('V1', 'Serialize HTML tables'),
    ('V2', 'Section-aware chunking without contextual headers'),
    ('V3', 'Add contextual chunk headers'),
    ('V4', 'Normalize lexical tokens'),
    ('V5', 'Parse queries and extract metric terms'),
    ('V6', 'Filter by company, document type and covered year'),
    ('V7', 'Rerank by metric coverage and source fields'),
    ('V8', 'Reserve evidence per comparison company'),
    ('V9', 'Abstain on missing entities, years or metrics'),
]


def prepare(corpus, level):
    chunks = []
    splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150)
    for filename, html in corpus.items():
        if level >= 2:
            document_chunks = h.chunk_document(filename, html)
            if level == 2:
                # Keep exactly the same boundaries and metadata as V3; remove only
                # the optional company/section prefix from each final chunk.
                document_chunks = [Document(page_content=c.page_content.split('\n', 1)[1],
                                            metadata=dict(c.metadata)) for c in document_chunks]
            chunks.extend(document_chunks)
            continue
        soup = BeautifulSoup(html, 'html.parser')
        meta = h._metadata(filename, soup)
        if level == 1:
            for table in soup.find_all('table'):
                table.replace_with(h.table_to_text(str(table)))
        text = soup.get_text('\n', strip=True)
        chunks.extend(Document(page_content=t, metadata=dict(meta))
                      for t in splitter.split_text(text))
    if level < 4:
        return {'chunks': chunks, 'bm25': BM25Okapi([c.page_content.lower().split() for c in chunks])}
    return h.build_index(chunks)


def search(index, question, level):
    if level < 4:
        scores = index['bm25'].get_scores(question.lower().split())
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:h.MAX_RETRIEVED]
        return [index['chunks'][i] for i in order]
    return h._retrieve(index, question, query_processing=level >= 5, filtering=level >= 6,
                       boosting=level >= 7, balanced=level >= 8, abstain=level >= 9)


def evaluate(data_folder, output_dir, offline=False, selected=None):
    folder, out = Path(data_folder), Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    corpus = h.load_corpus(folder / 'corpus')
    questions = h.load_json(folder / 'questions.json')
    gold = h.load_json(folder / 'ground_truth.json')
    summaries = []
    for level, (variant, change) in enumerate(VARIANTS):
        if selected and variant not in selected:
            continue
        start = time.perf_counter()
        index = prepare(corpus, level)
        built = time.perf_counter()
        retrieved = {qid: search(index, q, level) for qid, q in questions.items()}
        searched = time.perf_counter()
        before = h.GENERATOR_USAGE.summary()
        if offline:
            answers = {qid: None for qid in questions}
        else:
            with ThreadPoolExecutor(max_workers=8) as pool:
                def answer(qid):
                    return h.generate(questions[qid], retrieved[qid])
                answers = dict(zip(questions, pool.map(answer, questions)))
        elapsed = time.perf_counter() - start
        if elapsed > h.TIME_LIMIT_SECONDS:
            raise RuntimeError(f'{variant} exceeded the 30-minute limit')
        rows = []
        original = {id(c) for c in index['chunks']}
        for qid, q in questions.items():
            g, chunks = gold[qid], retrieved[qid]
            rows.append({'id': qid, 'category': g['category'], 'question': q,
                         'retrieved': ';'.join(sorted({c.metadata['source'] for c in chunks})),
                         'valid': len(chunks) <= 5 and all(id(c) in original for c in chunks),
                         'retrieval_hit': h.retrieval_hit(chunks, g) if g['evidence'] else '',
                         'answer': answers[qid],
                         'correct': h.answer_correct(answers[qid], g) if not offline else '',
                         'expected': g['answer']})
        answerable = [r for r in rows if gold[r['id']]['evidence']]
        unanswerable = [r for r in rows if not gold[r['id']]['evidence']]
        kept = sum(bool(r['retrieved']) for r in answerable) / len(answerable)
        rejected = sum(not r['retrieved'] for r in unanswerable) / len(unanswerable)
        after = h.GENERATOR_USAGE.summary()
        summary = {'variant': variant, 'change': change, 'mode': 'offline' if offline else 'live',
                   'chunks': len(index['chunks']),
                   'recall_at_5': sum(r['retrieval_hit'] for r in answerable) / len(answerable),
                   'kept': kept, 'rejected': rejected,
                   'abstention_points': 10 * max(0, kept + rejected - 1),
                   'accuracy': sum(r['correct'] for r in rows) / len(rows) if not offline else None,
                   'index_seconds': built - start, 'retrieval_seconds': searched - built,
                   'total_seconds': elapsed,
                   'generator_usage': {k: after[k] - before[k] for k in after},
                   'missed_evidence': [r['id'] for r in answerable if not r['retrieval_hit']],
                   'wrong_answers': [r['id'] for r in rows if r['correct'] is False]}
        with (out / f'{variant}_results.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (out / f'{variant}_summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        summaries.append(summary)
        print(json.dumps(summary), flush=True)
    (out / 'summary.json').write_text(json.dumps(summaries, indent=2) + '\n')
    return summaries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-folder', default='public_test')
    parser.add_argument('--output-dir', default='artifacts/ablation')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--variants', nargs='+', choices=[v for v, _ in VARIANTS])
    args = parser.parse_args()
    evaluate(args.data_folder, args.output_dir, args.offline, args.variants)
