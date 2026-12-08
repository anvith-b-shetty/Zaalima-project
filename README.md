# Autonomous Multimodal Scientific Discovery Agent

This project extracts and validates scientific data from PDFs and experiment-result
CSV files.

## Requirements

- Python 3.10 or newer
- PyMuPDF

Install project dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Member 4 modules

The Member 4 – Multimodal Processing implementation includes:

- **PDF text extraction:** [pdf_extractor.py](
  src/scientific_discovery/ingestion/pdf_extractor.py)
- **Figure extraction:** [figure_extractor.py](
  src/scientific_discovery/multimodal/figure_extractor.py)
- **Table extraction:** [table_extractor.py](
  src/scientific_discovery/multimodal/table_extractor.py)
- **Experiment CSV parsing:** [experiment_result_parser.py](
  src/scientific_discovery/multimodal/experiment_result_parser.py)
- **Experiment validation:** [experiment_result_validator.py](
  src/scientific_discovery/multimodal/experiment_result_validator.py)
- **Page-wise multimodal integration:** [multimodal_analyzer.py](
  src/scientific_discovery/multimodal/multimodal_analyzer.py)

## Usage

### Extract PDF text

```python
from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text

result = extract_pdf_text("test_paper.pdf")
print(result["total_pages"])
print(result["pages"][0]["text"])
```

### Extract figures and tables

```python
from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images
from src.scientific_discovery.multimodal.table_extractor import extract_tables

figures = extract_pdf_images("sample_with_images.pdf")
tables = extract_tables("sample_with_tables.pdf")

print(figures["total_images"])
print(tables["total_tables"])
```

### Parse and validate experiment results

The CSV must contain `sample_id`, `temperature_c`, `pH`, and
`enzyme_activity_u_ml`.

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

Missing required values, extra CSV fields, invalid numeric values, `NaN`,
and infinity are rejected with row-specific parser errors.

### Combine PDF text, figures and tables

```python
from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text
from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images
from src.scientific_discovery.multimodal.table_extractor import extract_tables
from src.scientific_discovery.multimodal.multimodal_analyzer import (
    analyze_multimodal_data,
)

text = extract_pdf_text("combined_scientific_test.pdf")
figures = extract_pdf_images("combined_scientific_test.pdf")
table_json_path = "combined_scientific_test_tables_extracted.json"
tables = extract_tables("combined_scientific_test.pdf", table_json_path)

combined = analyze_multimodal_data(
    "combined_scientific_test_images_extracted.json",
    table_json_path,
    text_json_path="combined_scientific_test_extracted.json",
)
print(combined["total_pages"])
print(combined["pages"][0]["text"])
print(combined["pages"][0]["images"])
print(combined["pages"][0]["tables"])
```

The combined JSON retains the source PDF filename and metadata, and groups
extracted text, image paths/metadata, and table headers/rows under their source
page numbers. The `text_json_path` argument is optional; omitting it preserves
the existing figures-and-tables-only call.

## Error handling

The Week 3 implementation provides explicit errors for:

- Missing or directory paths
- Wrong file extensions
- Corrupt or invalid PDFs
- Missing CSV columns and values
- Malformed CSV records
- Invalid numeric values, `NaN`, and infinity
- Malformed or incomplete extraction JSON
- PDF filename or page-count mismatches
- Encrypted PDFs, which are not supported by the extractors

## Run tests

From the project root:

```powershell
python -m unittest discover -s tests -v
```

The test suite covers experiment parsing and validation, PDF text extraction,
figure/table extraction, and page-wise multimodal integration.
