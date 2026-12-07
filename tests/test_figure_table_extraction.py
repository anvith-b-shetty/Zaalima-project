import shutil
import tempfile
import unittest
from pathlib import Path

from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images
from src.scientific_discovery.multimodal.table_extractor import extract_tables


class FigureTableExtractionTests(unittest.TestCase):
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
