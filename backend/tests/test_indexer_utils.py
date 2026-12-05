"""인덱서 유틸리티 테스트"""


def test_sparse_token_index_is_stable():
    from app.ingestion.indexer import _token_to_index

    assert _token_to_index("12345") == 12345
    assert _token_to_index("환불") == _token_to_index("환불")
    assert 0 <= _token_to_index("환불") < 2**31


def test_single_column_csv(tmp_path):
    from app.ingestion.parser import extract_text

    f = tmp_path / "names.csv"
    f.write_text("name\nalice\nbob\n", encoding="utf-8")
    result = extract_text(str(f))
    assert "alice" in result.text and "bob" in result.text
