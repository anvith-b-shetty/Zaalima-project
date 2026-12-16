import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import pymupdf

from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images
from src.scientific_discovery.multimodal.table_extractor import (
    extract_cell_text,
    extract_table_data,
    extract_table_headers,
    extract_tables,
    is_header_row,
)


class FigureTableExtractionTests(unittest.TestCase):
    def test_reconstructs_internal_headers_from_sample_pdf_text(self):
        expected_headers = [
            "Sample ID",
            "Temperature (C)",
            "pH",
            "Enzyme Activity (U/mL)",
        ]
        with pymupdf.open("sample_with_tables.pdf") as document:
            page = document[0]
            table = page.find_tables().tables[0]
            extracted_data = table.extract()

            # Simulate table extraction losing spaces while page text retains them.
            extracted_data[0] = [
                header.replace(" ", "")
                for header in extracted_data[0]
            ]
            headers = extract_table_headers(page, table, extracted_data)

        self.assertEqual(headers, expected_headers)
        self.assertTrue(is_header_row(extracted_data[0], headers))
        self.assertFalse(is_header_row(extracted_data[1], headers))

    def test_external_headers_are_not_reconstructed_from_table_cells(self):
        table = SimpleNamespace(
            header=SimpleNamespace(
                names=["External Header", "Unit (mL)"],
                external=True,
            ),
        )

        headers = extract_table_headers(None, table, [])

        self.assertEqual(headers, ["External Header", "Unit (mL)"])

    def test_header_cell_text_preserves_multiple_lines(self):
        document = pymupdf.open()
        page = document.new_page()
        page.insert_text((100, 100), "Long Scientific")
        page.insert_text((100, 115), "Header (mg/L)")

        text = extract_cell_text(page, (90, 85, 250, 125))

        document.close()
        self.assertEqual(text, "Long Scientific\nHeader (mg/L)")

    def test_cell_reconstruction_keeps_hyphens_and_decimal_points(self):
        id_words = [
            (1, 1, 7, 10, "S", 0, 0, 0),
            (7, 1, 10, 10, "-", 0, 1, 0),
            (10, 1, 25, 10, "001", 0, 2, 0),
        ]
        decimal_words = [
            (41, 1, 47, 10, "6", 0, 0, 0),
            (47, 1, 49, 10, ".", 0, 1, 0),
            (49, 1, 55, 10, "5", 0, 2, 0),
        ]

        class FakePage:
            def get_text(self, _kind, clip, sort):
                self.assert_sorted = sort
                return id_words if clip.x0 < 40 else decimal_words

        table = SimpleNamespace(
            rows=[
                SimpleNamespace(cells=[(0, 0, 40, 15), (40, 0, 80, 15)])
            ]
        )

        rows = extract_table_data(
            FakePage(),
            table,
            [["S 001", "65 ."]],
        )

        self.assertEqual(rows, [["S-001", "6.5"]])

    def test_extracts_figures_from_sample_pdf(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            pdf_path = temp / "sample_with_images.pdf"
            shutil.copy("sample_with_images.pdf", pdf_path)

            result = extract_pdf_images(
                pdf_path,
                temp / "images",
            )

            self.assertEqual(result["total_pages"], 2)
            self.assertEqual(result["total_images"], 2)
            self.assertTrue(
                any(page["image_count"] > 0 for page in result["pages"])
            )
            image = result["pages"][0]["images"][0]
            self.assertEqual(image["page_number"], 1)
            self.assertGreaterEqual(image["placement_count"], 1)
            self.assertTrue(Path(image["path"]).is_file())

    def test_extracts_tables_from_sample_pdf(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            pdf_path = temp / "sample_with_tables.pdf"
            output_path = temp / "tables.json"
            shutil.copy("sample_with_tables.pdf", pdf_path)

            result = extract_tables(pdf_path, output_path)

            self.assertEqual(result["total_pages"], 1)
            self.assertGreaterEqual(result["total_tables"], 1)
            self.assertTrue(output_path.is_file())
            table = result["pages"][0]["tables"][0]
            self.assertEqual(
                table["headers"],
                [
                    "Sample ID",
                    "Temperature (C)",
                    "pH",
                    "Enzyme Activity (U/mL)",
                ],
            )
            self.assertEqual(len(table["rows"]), 5)
            self.assertEqual(table["column_count"], 4)
            self.assertEqual(table["rows"][0], ["S-001", "20", "6.5", "12.4"])

    def test_pdfs_without_figures_or_tables_return_empty_page_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            image_pdf = temp / "sample_with_tables.pdf"
            table_pdf = temp / "sample_with_images.pdf"
            shutil.copy("sample_with_tables.pdf", image_pdf)
            shutil.copy("sample_with_images.pdf", table_pdf)

            figures = extract_pdf_images(image_pdf, temp / "empty_images")
            tables = extract_tables(table_pdf)

            self.assertEqual(figures["total_images"], 0)
            self.assertTrue(all(page["images"] == [] for page in figures["pages"]))
            self.assertEqual(tables["total_tables"], 0)
            self.assertTrue(all(page["tables"] == [] for page in tables["pages"]))

    def test_reused_image_is_saved_once_with_all_placements(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            with pymupdf.open("sample_with_images.pdf") as source:
                xref = source[0].get_images(full=True)[0][0]
                image_bytes = source.extract_image(xref)["image"]

            document = pymupdf.open()
            page = document.new_page()
            page.insert_image(
                pymupdf.Rect(40, 40, 200, 150),
                stream=image_bytes,
            )
            page.insert_image(
                pymupdf.Rect(220, 40, 380, 150),
                stream=image_bytes,
            )
            pdf_path = temp / "reused_image.pdf"
            document.save(pdf_path)
            document.close()

            result = extract_pdf_images(pdf_path, temp / "images")

            self.assertEqual(result["total_images"], 1)
            image = result["pages"][0]["images"][0]
            self.assertEqual(image["placement_count"], 2)
            self.assertEqual(len(image["bounding_boxes"]), 2)

    def test_extracts_tables_from_multiple_pages(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            with pymupdf.open("sample_with_tables.pdf") as source:
                document = pymupdf.open()
                document.insert_pdf(source)
                document.insert_pdf(source)
                pdf_path = temp / "multiple_tables.pdf"
                document.save(pdf_path)
                document.close()

            result = extract_tables(pdf_path)

            self.assertEqual(result["total_pages"], 2)
            self.assertEqual(result["total_tables"], 2)
            self.assertEqual(
                [page["table_count"] for page in result["pages"]],
                [1, 1],
            )

    def test_encrypted_pdfs_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "encrypted.pdf"
            document = pymupdf.open()
            document.new_page()
            document.save(
                pdf_path,
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="owner",
                user_pw="user",
            )
            document.close()

            with self.assertRaisesRegex(ValueError, "Encrypted PDF"):
                extract_pdf_images(pdf_path, Path(temp_dir) / "images")
            with self.assertRaisesRegex(ValueError, "Encrypted PDF"):
                extract_tables(pdf_path)

    def test_missing_figure_pdf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.pdf"

            with self.assertRaises(FileNotFoundError):
                extract_pdf_images(missing)

    def test_missing_table_pdf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.pdf"

            with self.assertRaises(FileNotFoundError):
                extract_tables(missing)

    def test_invalid_extensions_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            invalid = temp / "invalid.txt"
            invalid.write_text("not a pdf", encoding="utf-8")

            with self.assertRaises(ValueError):
                extract_pdf_images(invalid)
            with self.assertRaises(ValueError):
                extract_tables(invalid)

    def test_corrupt_pdf_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            corrupt = temp / "corrupt.pdf"
            corrupt.write_bytes(b"not a PDF")

            with self.assertRaises(ValueError):
                extract_pdf_images(corrupt)
            with self.assertRaises(ValueError):
                extract_tables(corrupt)


if __name__ == "__main__":
    unittest.main()
