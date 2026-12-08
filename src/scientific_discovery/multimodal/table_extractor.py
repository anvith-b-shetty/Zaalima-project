
import pymupdf
import json
from pathlib import Path


def extract_cell_text(page, cell):
    """
    Extract text from a table cell using its coordinates.
    """

    if cell is None:
        return ""

    rect = pymupdf.Rect(cell)

    words = page.get_text(
        "words",
        clip=rect,
        sort=True
    )

    if not words:
        return ""

    heights = sorted(max(0.0, word[3] - word[1]) for word in words)
    median_height = heights[len(heights) // 2]
    baseline_tolerance = max(1.0, min(3.0, median_height * 0.25))

    lines = []
    for word in sorted(words, key=lambda item: (item[3], item[0])):
        baseline = word[3]
        if (
            not lines
            or baseline - lines[-1]["baseline"] > baseline_tolerance
        ):
            lines.append({"baseline": baseline, "words": [word]})
        else:
            line = lines[-1]
            line["words"].append(word)
            line["baseline"] = sum(
                item[3] for item in line["words"]
            ) / len(line["words"])

    extracted_lines = []
    tight_left_punctuation = "-‐‑‒–—.,;:!?%)]}"
    tight_right_punctuation = "-‐‑‒–—([{"
    for line in lines:
        line_words = sorted(line["words"], key=lambda item: item[0])
        line_text = line_words[0][4]
        previous_word = line_words[0]

        for word in line_words[1:]:
            gap = word[0] - previous_word[2]
            word_height = min(
                previous_word[3] - previous_word[1],
                word[3] - word[1],
            )
            space_threshold = max(0.5, word_height * 0.16)
            previous_text = previous_word[4]
            current_text = word[4]
            punctuation_is_attached = (
                current_text[:1] in tight_left_punctuation
                or previous_text[-1:] in tight_right_punctuation
            )
            separator = (
                " "
                if gap > space_threshold and not punctuation_is_attached
                else ""
            )
            line_text += separator + current_text
            previous_word = word

        extracted_lines.append(line_text)

    return "\n".join(extracted_lines).strip()


def extract_table_data(page, table, extracted_data):
    """Reconstruct cell text from page geometry, falling back to table text."""

    rows = []
    for row_number, table_row in enumerate(table.rows):
        fallback_row = (
            extracted_data[row_number]
            if row_number < len(extracted_data)
            else []
        )
        row = []
        for column_number, cell in enumerate(table_row.cells):
            fallback_text = (
                fallback_row[column_number]
                if column_number < len(fallback_row)
                else ""
            )
            cell_text = extract_cell_text(page, cell)
            row.append(cell_text if cell_text else fallback_text)
        rows.append(row)

    return rows or extracted_data


def extract_table_headers(page, table, extracted_data):
    """Rebuild internal headers from page text rather than normalized labels."""

    header_info = getattr(table, "header", None)
    header_is_external = bool(getattr(header_info, "external", False))
    if header_is_external:
        header_names = getattr(header_info, "names", None)
        return [
            "" if name is None else str(name).strip()
            for name in (header_names or [])
        ]

    headers = list(extracted_data[0]) if extracted_data else []
    header_cells = table.rows[0].cells if table.rows else []
    if len(headers) < len(header_cells):
        headers.extend([""] * (len(header_cells) - len(headers)))

    for column_number, cell in enumerate(header_cells):
        cell_text = extract_cell_text(page, cell)
        if cell_text:
            headers[column_number] = cell_text

    return headers


def is_header_row(row, headers):
    """Compare header cells without being sensitive to spacing differences."""

    if not row or len(row) != len(headers) or not any(headers):
        return False

    def normalize(value):
        return "".join(str(value).split()).casefold()

    return all(
        normalize(cell) == normalize(header)
        for cell, header in zip(row, headers)
    )


def extract_tables(pdf_path, output_path=None):
    """
    Extract scientific tables from PDF files using PyMuPDF.
    """

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    if not pdf_path.is_file():
        raise ValueError("The provided PDF path is not a file.")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Please provide a PDF file.")

    try:
        with pymupdf.open(pdf_path) as document:
            if document.needs_pass:
                raise ValueError(f"Encrypted PDF is not supported: {pdf_path}")

            result = {
                "filename": pdf_path.name,
                "total_pages": len(document),
                "total_tables": 0,
                "pages": []
            }

            for page_number, page in enumerate(document, start=1):
                page_data = {
                    "page_number": page_number,
                    "table_count": 0,
                    "tables": []
                }

                try:
                    found_tables = page.find_tables().tables
                    for table_number, table in enumerate(
                        found_tables, start=1
                    ):
                        table_data = [
                            [
                                "" if cell is None else str(cell).strip()
                                for cell in row
                            ]
                            for row in table.extract()
                        ]
                        extracted_data = extract_table_data(
                            page,
                            table,
                            table_data,
                        )

                        header_info = getattr(table, "header", None)
                        header_is_external = bool(
                            getattr(header_info, "external", False)
                        )
                        headers = extract_table_headers(
                            page,
                            table,
                            extracted_data,
                        )

                        rows = extracted_data
                        if (
                            not header_is_external
                            and extracted_data
                            and is_header_row(extracted_data[0], headers)
                        ):
                            rows = extracted_data[1:]

                        column_count = max(
                            (len(row) for row in extracted_data),
                            default=len(headers),
                        )
                        table_data = {
                            "page_number": page_number,
                            "table_number": table_number,
                            "row_count": len(extracted_data),
                            "column_count": column_count,
                            "headers": headers,
                            "rows": rows,
                            "data": extracted_data,
                        }
                        page_data["tables"].append(table_data)

                    page_data["table_count"] = len(page_data["tables"])
                except (RuntimeError, ValueError) as error:
                    raise ValueError(
                        f"Could not extract tables from page {page_number} "
                        f"of {pdf_path}: {error}"
                    ) from error

                result["total_tables"] += page_data["table_count"]
                result["pages"].append(page_data)

    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise ValueError(f"Invalid PDF file: {pdf_path}") from error

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(
            parents=True, exist_ok=True
        )

        with open(
            output_path, "w", encoding="utf-8"
        ) as file:
            json.dump(
                result,
                file,
                indent=4,
                ensure_ascii=False
            )

    return result
