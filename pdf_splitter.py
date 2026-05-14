"""Command-line PDF splitter.

This module provides a small CLI for splitting PDF files into individual
pages, page ranges, or equally-sized chunks. It uses ``pypdf`` for reading and
writing PDF content and keeps the splitting logic separate from the CLI so it
can be tested without touching the filesystem.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


class PdfSplitterError(ValueError):
    """Raised when the requested split operation is invalid."""


@dataclass(frozen=True)
class PageRange:
    """A one-based, inclusive page range requested by the user."""

    start: int
    end: int

    def validate(self, total_pages: int) -> None:
        if self.start < 1 or self.end < 1:
            raise PdfSplitterError("Page numbers must be 1 or higher.")
        if self.start > self.end:
            raise PdfSplitterError(f"Invalid page range {self.start}-{self.end}: start is after end.")
        if self.end > total_pages:
            raise PdfSplitterError(
                f"Page range {self.start}-{self.end} exceeds document length ({total_pages} pages)."
            )

    @property
    def label(self) -> str:
        return f"{self.start}" if self.start == self.end else f"{self.start}-{self.end}"

    def zero_based_indexes(self) -> range:
        return range(self.start - 1, self.end)


_RANGE_RE = re.compile(r"^(?P<start>\d+)(?:-(?P<end>\d+))?$")


def parse_ranges(raw_ranges: str) -> list[PageRange]:
    """Parse a comma-separated range string such as ``1-3,5,9-10``."""

    ranges: list[PageRange] = []
    for raw_part in raw_ranges.split(","):
        part = raw_part.strip()
        if not part:
            continue
        match = _RANGE_RE.fullmatch(part)
        if not match:
            raise PdfSplitterError(f"Invalid range '{part}'. Use examples like 1, 2-4, or 1-3,7.")
        start = int(match.group("start"))
        end = int(match.group("end") or start)
        ranges.append(PageRange(start, end))

    if not ranges:
        raise PdfSplitterError("At least one page range is required.")
    return ranges


def build_ranges(total_pages: int, *, mode: str, ranges: str | None = None, every: int | None = None) -> list[PageRange]:
    """Build page ranges for a document based on the selected split mode."""

    if total_pages < 1:
        raise PdfSplitterError("The PDF does not contain any pages.")

    if mode == "pages":
        return [PageRange(page, page) for page in range(1, total_pages + 1)]

    if mode == "ranges":
        if ranges is None:
            raise PdfSplitterError("--ranges is required when using --mode ranges.")
        parsed_ranges = parse_ranges(ranges)
        for page_range in parsed_ranges:
            page_range.validate(total_pages)
        return parsed_ranges

    if mode == "chunks":
        if every is None:
            raise PdfSplitterError("--every is required when using --mode chunks.")
        if every < 1:
            raise PdfSplitterError("--every must be 1 or higher.")
        return [PageRange(start, min(start + every - 1, total_pages)) for start in range(1, total_pages + 1, every)]

    raise PdfSplitterError(f"Unknown split mode '{mode}'.")


def safe_stem(path: Path) -> str:
    """Return a filesystem-friendly filename stem for generated output files."""

    return re.sub(r"[^A-Za-z0-9._-]+", "_", path.stem).strip("._-") or "document"


def split_pdf(
    input_pdf: Path,
    output_dir: Path,
    page_ranges: Sequence[PageRange],
    *,
    overwrite: bool = False,
) -> list[Path]:
    """Split ``input_pdf`` into ``output_dir`` using the provided page ranges."""

    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError as exc:  # pragma: no cover - depends on the runtime environment
        raise PdfSplitterError("Missing dependency 'pypdf'. Install it with: pip install -r requirements.txt") from exc

    if not input_pdf.is_file():
        raise PdfSplitterError(f"Input PDF not found: {input_pdf}")

    reader = PdfReader(str(input_pdf))
    total_pages = len(reader.pages)
    for page_range in page_ranges:
        page_range.validate(total_pages)

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(input_pdf)
    written_files: list[Path] = []

    for page_range in page_ranges:
        output_file = output_dir / f"{stem}_pages_{page_range.label}.pdf"
        if output_file.exists() and not overwrite:
            raise PdfSplitterError(f"Refusing to overwrite existing file: {output_file}")

        writer = PdfWriter()
        for page_index in page_range.zero_based_indexes():
            writer.add_page(reader.pages[page_index])

        with output_file.open("wb") as handle:
            writer.write(handle)
        written_files.append(output_file)

    return written_files


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Split a PDF into pages, ranges, or fixed-size chunks.")
    parser.add_argument("input_pdf", type=Path, help="Path to the PDF file to split.")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("split-pdfs"), help="Directory for generated PDFs.")
    parser.add_argument(
        "--mode",
        choices=("pages", "ranges", "chunks"),
        default="pages",
        help="Split strategy: every page, selected page ranges, or fixed-size chunks.",
    )
    parser.add_argument("--ranges", help="Comma-separated one-based page ranges, for example: 1-3,5,8-10.")
    parser.add_argument("--every", type=int, help="Number of pages per output file when --mode chunks is used.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite generated files if they already exist.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    try:
        # Read once here to determine page count for automatic range building.
        from pypdf import PdfReader

        total_pages = len(PdfReader(str(args.input_pdf)).pages)
        page_ranges = build_ranges(total_pages, mode=args.mode, ranges=args.ranges, every=args.every)
        written_files = split_pdf(args.input_pdf, args.output_dir, page_ranges, overwrite=args.overwrite)
    except (PdfSplitterError, ImportError, OSError) as exc:
        if isinstance(exc, ImportError) and exc.name == "pypdf":
            parser.error("Missing dependency 'pypdf'. Install it with: pip install -r requirements.txt")
        parser.error(str(exc))

    for output_file in written_files:
        print(output_file)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
