"""OCR 필요 여부 판단 (언어 무관) 테스트"""

from app.core.ocr import _is_text_garbled


def test_english_text_is_not_garbled():
    assert not _is_text_garbled("The refund policy allows returns within 14 days of purchase. " * 3)


def test_korean_text_is_not_garbled():
    assert not _is_text_garbled("환불은 구매일로부터 14일 이내에 가능합니다. 영수증을 지참해 주세요.")


def test_german_with_umlauts_is_not_garbled():
    assert not _is_text_garbled("Die Rückerstattung ist innerhalb von vierzehn Tagen möglich. Größe egal.")


def test_empty_or_scanned_page_needs_ocr():
    assert _is_text_garbled("")
    assert _is_text_garbled("  \n 12 \n")


def test_mojibake_needs_ocr():
    assert _is_text_garbled("ÆÄÀÏ ÀÇ ³»¿ëÀ» È®ÀÎÇÏ¼¼¿ä ÆÄÀÏ ÀÇ ³»¿ë")


def test_replacement_chars_need_ocr():
    assert _is_text_garbled("�" * 30 + "abc")
