# PDF Splitter

A small Python command-line tool for splitting PDF files into separate pages,
custom page ranges, or fixed-size chunks.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Split every page into its own PDF:

```bash
python pdf_splitter.py document.pdf --output-dir output
```

Split selected page ranges:

```bash
python pdf_splitter.py document.pdf --mode ranges --ranges 1-3,5,8-10 --output-dir output
```

Split into chunks of two pages per file:

```bash
python pdf_splitter.py document.pdf --mode chunks --every 2 --output-dir output
```

Generated files use the original PDF name plus the included page range, for
example `document_pages_1-3.pdf`.
