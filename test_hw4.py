"""Offline regression tests: public scoring contracts and independent synthetic cases."""
from pathlib import Path
from unittest.mock import patch

import pytest
from langchain_core.documents import Document

import hw4 as h

ROOT = Path(__file__).parent / 'public_test'


@pytest.fixture(scope='module')
def public_data():
    corpus = h.load_corpus(ROOT / 'corpus')
    by_file = {name: h.chunk_document(name, html) for name, html in corpus.items()}
    chunks = [c for cs in by_file.values() for c in cs]
    return by_file, chunks, h.build_index(chunks)


@pytest.mark.parametrize('table', h.load_json(ROOT / 'tables.json'), ids=lambda t: t['caption'])
def test_table_to_text_keeps_all_labelled_cells(table):
    with patch.object(h, 'make_llm', side_effect=AssertionError('Parsing must be deterministic')):
        assert h.table_score(h.table_to_text(table['html']), table) == 1.0


def test_table_to_text_preserves_zero_negative_and_column_spans():
    html = '''<table><caption>USD millions</caption><thead>
    <tr><th rowspan="2">Metric</th><th colspan="2">Actual</th></tr>
    <tr><th>2031</th><th>2030</th></tr></thead><tbody>
    <tr><th scope="row">Net income</th><td>(12.4)</td><td>0.0</td></tr>
    </tbody></table>'''
    result = h.table_to_text(html)
    assert 'USD millions' in result
    assert 'Net income | Actual / 2031: (12.4) | Actual / 2030: 0.0' in result
    assert h.table_to_text('<p>No table</p>') == ''


def test_table_to_text_splits_wide_rows():
    cols = ''.join(f'<th>FY{2030+i}</th>' for i in range(30))
    vals = ''.join(f'<td>{i},234.5</td>' for i in range(30))
    result = h.table_to_text(f'<table><thead><tr><th></th>{cols}</tr></thead>'
                             f'<tr><td>Sales</td>{vals}</tr></table>')
    assert all(len(line) <= 400 for line in result.splitlines())
    for i in range(30):
        assert any('Sales' in line and f'FY{2030+i}' in line and f'{i},234.5' in line
                   for line in result.splitlines())


def test_chunk_document_all_public_contracts(public_data):
    by_file, chunks, _ = public_data
    for filename, meta in h.load_json(ROOT / 'docs.json').items():
        assert h.document_problems(by_file[filename], None, meta, filename) == []
    assert all(len(c.page_content) <= 1500 for c in chunks)


@pytest.mark.parametrize('subtitle, expected_type, year', [
    ('Annual Report 2031', 'annual_report', 2031),
    ('Fourth Quarter and Full Year 2031 Earnings Conference Call', 'earnings_call', 2031),
    ('FY2031 results review: improving', 'research_report', 2031),
])
def test_chunk_document_uses_cover_year_not_publication_date(subtitle, expected_type, year):
    html = f'<html><body><h1>Juniper Analytics Ltd. (JPRA)</h1><h2>{subtitle}</h2>' \
           '<p>Date: 21 February 2032</p><h3>Notes</h3><p>' + ('Evidence 19.7. ' * 300) + '</p></body></html>'
    with patch.object(h, 'make_llm', side_effect=AssertionError('No model in chunking')):
        chunks = h.chunk_document('renamed.html', html)
    assert chunks
    assert all(c.metadata['company'] == 'Juniper Analytics Ltd.' for c in chunks)
    assert all(c.metadata['fiscal_year'] == year and c.metadata['doc_type'] == expected_type for c in chunks)
    assert all(c.metadata['source'] == 'renamed.html' and len(c.page_content) <= 1500 for c in chunks)
    assert '19.7' in ''.join(c.page_content for c in chunks)


def test_chunk_document_invalid_cover_is_explicit():
    with pytest.raises(ValueError, match='Cannot identify company and reporting year'):
        h.chunk_document('bad.html', '<html><p>Unidentified report</p></html>')


@pytest.mark.parametrize('question, companies, year, kind', [
    ("What was Juniper Analytics' operating income in FY2031?", ['Juniper Analytics'], 2031, 'annual_report'),
    ("How much cash did Juniper Analytical Systems hold at 31 December 2030?", ['Juniper Analytical Systems'], 2030, 'annual_report'),
    ("Which company had more employees at 31 December 2030: Juniper Analytics or Cedar Payments?", ['Juniper Analytics', 'Cedar Payments'], 2030, 'annual_report'),
    ("What FY2032 revenue does Summit Equity Research forecast for Juniper Analytics, in USD millions?", ['Juniper Analytics'], 2032, 'research_report'),
    ("What investment rating does Summit Securities give Juniper Analytics in its FY2031 results review?", ['Juniper Analytics'], 2031, 'research_report'),
    ("What 12-month target price does Summit Capital set for Juniper Analytics' shares in its FY2031 results review?", ['Juniper Analytics'], 2031, 'research_report'),
    ("Which audit firm audited Juniper Analytics' financial statements for FY2031?", ['Juniper Analytics'], 2031, 'annual_report'),
    ("On its earnings call, what revenue growth did Juniper Analytics' management guide for FY2032?", ['Juniper Analytics'], 2032, 'earnings_call'),
    ("In which city is Juniper Analytics headquartered?", ['Juniper Analytics'], None, 'annual_report'),
])
def test_parse_query_unseen_names_and_semantics(question, companies, year, kind):
    assert h.parse_query(question) == {'companies': companies, 'fiscal_year': year, 'doc_type': kind}


def test_parse_query_all_public_fields():
    gold = h.load_json(ROOT / 'ground_truth.json')
    for qid, question in h.load_json(ROOT / 'questions.json').items():
        assert h.parse_score(h.parse_query(question), gold[qid]) == 1, qid


@pytest.fixture
def synthetic_index():
    a, b = 'Juniper Analytics', 'Cedar Payments'
    def chunk(company, text, source, kind='annual_report'):
        return Document(page_content=text, metadata={'source': source, 'company': company,
                        'fiscal_year': 2031, 'doc_type': kind, 'section': 'Financial summary', 'kind': 'table'})
    chunks = [chunk(a, f'Cash and cash equivalents | 2031: 71.8 | 2030: 53.2\nExtra {i}', f'a{i}.html')
              for i in range(8)]
    chunks += [chunk(b, 'Cash and cash equivalents | 2031: 97.1 | 2030: 62.4', 'b.html'),
               chunk(a, 'Revenue | FY2031A: 93.7 | FY2032E: 108.2', 'forecast.html', 'research_report')]
    return h.build_index(chunks), chunks


@pytest.mark.parametrize('question', [
    "What were Juniper Analytical Systems' cash and cash equivalents in FY2031?",
    "What were Juniper Analytics' cash and cash equivalents in FY2025?",
    "What were Juniper Analytics' charitable donations in FY2031?",
    "Which company held more cash in FY2031: Juniper Analytics or Unknown Logistics?",
])
def test_retrieve_rejects_missing_evidence(synthetic_index, question):
    index, _ = synthetic_index
    assert h.retrieve(index, question) == []


def test_retrieve_comparison_reserves_each_company(synthetic_index):
    index, original = synthetic_index
    chunks = h.retrieve(index, 'Which company held more cash and cash equivalents at 31 December 2030: Juniper Analytics or Cedar Payments?')
    assert 0 < len(chunks) <= 5
    assert {c.metadata['company'] for c in chunks} == {'Juniper Analytics', 'Cedar Payments'}
    assert all(any(c is source for source in original) for c in chunks)
    assert any('62.4' in c.page_content for c in chunks)


def test_retrieve_future_forecast_in_earlier_report(synthetic_index):
    index, _ = synthetic_index
    chunks = h.retrieve(index, 'What FY2032 revenue does Summit Research forecast for Juniper Analytics, in USD millions?')
    assert chunks and any('108.2' in c.page_content for c in chunks)
    assert all(c.metadata['fiscal_year'] == 2031 for c in chunks)


def test_retrieve_empty_index():
    assert h.retrieve(h.build_index([]), 'What was revenue?') == []


def test_retrieve_public_recall_and_abstention(public_data):
    _, original, index = public_data
    gold = h.load_json(ROOT / 'ground_truth.json')
    for qid, question in h.load_json(ROOT / 'questions.json').items():
        chunks = h.retrieve(index, question)
        assert len(chunks) <= 5
        assert all(any(c is source for source in original) for c in chunks)
        if gold[qid]['evidence']:
            assert h.retrieval_hit(chunks, gold[qid]), qid
        else:
            assert chunks == [], qid


@pytest.mark.parametrize('question, name', [
    ('What was the revenue of Juniper Analytics in FY2031?', 'Juniper Analytics'),
    ('What was the revenue for Juniper Analytics in FY2031?', 'Juniper Analytics'),
    ('Who was the CFO of Juniper Analytics at the end of FY2031?', 'Juniper Analytics'),
    ('What was the revenue of Juniper Analytical Systems in FY2031?', 'Juniper Analytical Systems'),
])
def test_parse_query_of_for_phrasing(question, name):
    assert h.parse_query(question) == {'companies': [name], 'fiscal_year': 2031,
                                       'doc_type': 'annual_report'}


@pytest.mark.parametrize('qid, question', [
    ('q002', 'What was the revenue of Brightwater Software in FY2025, in USD millions?'),
    ('q014', "Who was Halcyon Freight's CFO at the end of FY2025?"),
    ('q010', "Who was Brightwater Software's CEO at the end of FY2025?"),
    ('q048', 'Who was the CFO of Northgate Robotics at the end of FY2025?'),
])
def test_retrieve_paraphrases_keep_required_evidence(public_data, qid, question):
    _, _, index = public_data
    gold = h.load_json(ROOT / 'ground_truth.json')[qid]
    assert h.parse_score(h.parse_query(question), gold) == 1
    assert h.retrieval_hit(h.retrieve(index, question), gold)


def test_retrieve_of_phrase_unknown_company(synthetic_index):
    index, _ = synthetic_index
    assert h.retrieve(index, 'What was the cash of Juniper Analytical Systems in FY2031?') == []


def test_ablation_header_stage_keeps_chunk_boundaries():
    import ablation
    corpus = h.load_corpus(ROOT / 'corpus')
    before = ablation.prepare(corpus, 2)['chunks']
    after = ablation.prepare(corpus, 3)['chunks']
    assert len(before) == len(after)
    for a, b in zip(before, after):
        assert a.metadata == b.metadata
        assert b.page_content.endswith(a.page_content)
        prefix = b.page_content[:-len(a.page_content)]
        assert prefix == f"{b.metadata['company']} | {b.metadata['section']}\n"


def test_ablation_final_matches_submission(public_data):
    import ablation
    _, _, index = public_data
    for question in h.load_json(ROOT / 'questions.json').values():
        a = ablation.search(index, question, len(ablation.VARIANTS) - 1)
        b = h.retrieve(index, question)
        assert [id(c) for c in a] == [id(c) for c in b]
