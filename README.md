# Autonomous Multimodal Scientific Discovery Agent

The Member 4 multimodal processing components extract PDF text, embedded
images, and tables, then combine the results by source page. A separate
experiment-results utility parses and validates scientific CSV data.

## Architecture and workflow

The PDF workflow uses four modules:

1. `src/scientific_discovery/ingestion/pdf_extractor.py` extracts text and
   PDF metadata page by page.
2. `src/scientific_discovery/multimodal/figure_extractor.py` extracts
   embedded PDF images and records their page placements.
3. `src/scientific_discovery/multimodal/table_extractor.py` detects tables,
   reconstructs cell text, and returns headers and rows.
4. `src/scientific_discovery/multimodal/multimodal_analyzer.py` reads the
   generated JSON files and combines text, images, and tables by page number.

The extractors accept a PDF path. The analyzer accepts figure and table JSON
paths and optionally the text JSON path. It checks that the reported PDF
filenames and page counts match; it also checks that declared image and table
counts agree with the page contents. Missing page entries are treated as pages
with no extracted content.

## Requirements and installation

- Python 3.10 or newer
- PyMuPDF 1.24 or newer (`pymupdf` import)

Install the declared dependency from the project root:

```powershell
python -m pip install -r requirements.txt
```

No OCR engine or additional package is installed or required by these
extractors.

## PDF extraction APIs

These modules expose Python functions; they do not define standalone
`python -m ...` command-line interfaces.

### Text extraction

```python
from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text

text_result = extract_pdf_text("paper.pdf")
print(text_result["pages"][0]["text"])
```

The function returns the PDF filename, PyMuPDF document metadata, total page
count, and a `pages` list. Each page contains `page_number`, extracted `text`,
and `is_empty`. It also writes `<pdf-stem>_extracted.json` beside the PDF.

### Figure and image extraction

```python
from src.scientific_discovery.multimodal.figure_extractor import (
    extract_pdf_images,
)

figure_result = extract_pdf_images("paper.pdf")
```

By default, image files are written to `<pdf-stem>_images/`, and extraction
metadata is written to `<pdf-stem>_images_extracted.json` beside the PDF.
Pass `output_dir` to choose another image directory.

The JSON contains PDF metadata and, for each page, an image count and image
records. Successful records include the page and image numbers, image xref,
filename and path, format, pixel width and height, byte size, placement count,
and placement bounding boxes in PDF page coordinates. Repeated references to
the same image on one page are saved once, with all of that page's placements
recorded. An image extraction error is represented by an error record.

### Table extraction

```python
from src.scientific_discovery.multimodal.table_extractor import extract_tables

table_result = extract_tables("paper.pdf", "paper_tables.json")
```

The optional `output_path` writes the returned JSON; without it, the function
returns the result without writing a table JSON file. Table detection uses
PyMuPDF's page table finder. Cell text is reconstructed from page text within
the detected cell bounds, with the table extraction's cell text as a fallback.
Internal headers are reconstructed from their cells; external headers use the
names reported by PyMuPDF.

Each table record contains `page_number`, `table_number`, `row_count`,
`column_count`, `headers`, `rows`, and `data`. `data` contains the complete
extracted row matrix; when an internal header is recognized, `rows` contains
the data rows without that header. Accordingly, `row_count` counts rows in
`data`, including an internal header when present. Cell text reconstruction
preserves spacing, decimal marks, and attached punctuation where those are
available in the PDF text.

## Combining extracted content

Run all extractors on the same PDF, then pass their generated JSON paths to the
analyzer:

```python
from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text
from src.scientific_discovery.multimodal.figure_extractor import (
    extract_pdf_images,
)
from src.scientific_discovery.multimodal.table_extractor import extract_tables
from src.scientific_discovery.multimodal.multimodal_analyzer import (
    analyze_multimodal_data,
)

pdf_path = "paper.pdf"
extract_pdf_text(pdf_path)
extract_pdf_images(pdf_path)
extract_tables(pdf_path, "paper_tables.json")

combined = analyze_multimodal_data(
    "paper_images_extracted.json",
    "paper_tables.json",
    text_json_path="paper_extracted.json",
)
print(combined["pages"][0])
```

`analyze_multimodal_data(figure_json_path, table_json_path, output_path=None,
text_json_path=None)` keeps the existing figures-and-tables-only interface;
text input is optional. If `output_path` is omitted, the combined JSON is
written beside the figure JSON as
`<source-pdf-stem>_multimodal_analysis.json`.

The combined JSON contains the source filename, page and modality totals, and a
page list. Each page contains its `page_number`, `text`, `text_is_empty`,
`is_empty`, image count and image records, and table count and table records.
When text JSON is provided, top-level PDF metadata is included. A
`source_document` object records the filename and page count. The image and
table totals are checked against the corresponding per-page collections before
combination.

## Input and output formats

- **PDF input:** a local `.pdf` file that PyMuPDF can open. Encrypted PDFs are
  not supported.
- **Text output:** UTF-8 JSON with `filename`, `metadata`, `total_pages`, and
  page entries containing `page_number`, `text`, and `is_empty`.
- **Figure output:** UTF-8 JSON with `filename`, `metadata`, `total_pages`,
  `total_images`, `output_directory`, and per-page image records. Extracted
  image files are written separately.
- **Table output:** UTF-8 JSON with `filename`, `total_pages`, `total_tables`,
  and per-page table records.
- **Combined output:** UTF-8 JSON containing the source document, totals, and
  page-wise text, image, and table content.

The extraction functions return the same structures they write to JSON.
Missing input files, directories supplied in place of PDFs, unsupported file
extensions, invalid/corrupt PDFs, and encrypted PDFs are reported as errors.
The analyzer rejects malformed/incomplete JSON, mismatched source filenames
or page counts, and image/table totals that disagree with page content.

## Running the extractors

From the project root, the functions can be called from PowerShell with
`python -c`:

```powershell
python -c "from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text; extract_pdf_text('paper.pdf')"
python -c "from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images; extract_pdf_images('paper.pdf')"
python -c "from src.scientific_discovery.multimodal.table_extractor import extract_tables; extract_tables('paper.pdf', 'paper_tables.json')"
python -c "from src.scientific_discovery.multimodal.multimodal_analyzer import analyze_multimodal_data; analyze_multimodal_data('paper_images_extracted.json', 'paper_tables.json', text_json_path='paper_extracted.json')"
```

Use the same PDF path and matching generated JSON paths for one analysis.
Substitute the actual input PDF filename in the first three commands.

## Experiment-result CSV utility

The separate experiment-result parser expects a CSV with
`sample_id`, `temperature_c`, `pH`, and `enzyme_activity_u_ml` columns:

```python
from src.scientific_discovery.multimodal.experiment_result_parser import (
    parse_experiment_results,
)
from src.scientific_discovery.multimodal.experiment_result_validator import (
    validate_experiment_results,
)

result = parse_experiment_results(
    "datasets/scientific_experiments/enzyme_activity.csv"
)
validation = validate_experiment_results(result)
print(validation["valid"])
print(validation["issues"])
```

The parser rejects missing required values, extra CSV fields, invalid numeric
values, `NaN`, and infinity.

## Tests and verified scenarios

Run the complete test suite from the project root:

```powershell
python -m unittest discover -s tests -v
```

The tests cover text extraction from blank and multi-page PDFs; invalid,
corrupt, and encrypted input handling; PDFs with and without images or tables;
multiple image placements and multiple tables; a generated four-page
multimodal PDF with text, figures, tables, a raster-only scanned page, a
text-only page, and a blank page; page-number and placement associations;
table headers, rows, decimal values, and punctuation; analyzer integration and
JSON consistency; and experiment CSV parsing and validation.

The verified full-suite result is **37 tests passing**. The generated scanned
page is extracted as an image, while the text extractor returns no text for
that page.

## Known limitations and possible future improvements

- OCR is not implemented. Scanned/image-only pages can be extracted as images,
  but their text is not recognized.
- Figure extraction finds embedded PDF images; it does not identify semantic
  figures, extract captions, or render vector-only charts as image files.
- Table detection depends on PyMuPDF's layout heuristics. Borderless, nested,
  multi-column, or otherwise complex tables may need manual review.
- Extracted text and table values are limited by the source PDF's text layer
  and reading order. Image-only text is unavailable without OCR.

OCR integration, improved handling of complex table layouts, and richer
figure/caption association are possible future improvements; they are not
implemented features.
