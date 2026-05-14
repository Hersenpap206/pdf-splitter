from pathlib import Path

import pytest

from pdf_splitter import PageRange, PdfSplitterError, build_ranges, parse_ranges, safe_stem


def test_parse_ranges_supports_single_pages_and_ranges():
    assert parse_ranges("1-3, 5, 8-10") == [PageRange(1, 3), PageRange(5, 5), PageRange(8, 10)]


def test_parse_ranges_rejects_invalid_input():
    with pytest.raises(PdfSplitterError, match="Invalid range"):
        parse_ranges("1-two")


def test_build_ranges_for_individual_pages():
    assert build_ranges(3, mode="pages") == [PageRange(1, 1), PageRange(2, 2), PageRange(3, 3)]


def test_build_ranges_for_chunks_caps_final_chunk():
    assert build_ranges(5, mode="chunks", every=2) == [PageRange(1, 2), PageRange(3, 4), PageRange(5, 5)]


def test_build_ranges_validates_custom_ranges_against_page_count():
    with pytest.raises(PdfSplitterError, match="exceeds document length"):
        build_ranges(4, mode="ranges", ranges="2-5")


def test_safe_stem_removes_unsafe_filename_characters():
    assert safe_stem(Path("Quarterly report (final)!.pdf")) == "Quarterly_report_final"
