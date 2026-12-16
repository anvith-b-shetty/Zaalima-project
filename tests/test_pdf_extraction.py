import tempfile
import unittest
from pathlib import Path

import pymupdf

from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text


class PdfExtractionTests(unittest.TestCase):
    def test_missing_pdf_raises_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.pdf"

            with self.assertRaises(FileNotFoundError):
                extract_pdf_text(missing)

    def test_invalid_extension_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            invalid = Path(temp_dir) / "document.txt"
            invalid.write_text("not a pdf", encoding="utf-8")

            with self.assertRaises(ValueError):
                extract_pdf_text(invalid)

    def test_corrupt_pdf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            corrupt = Path(temp_dir) / "corrupt.pdf"
            corrupt.write_bytes(b"not a PDF")

            with self.assertRaises(ValueError):
                extract_pdf_text(corrupt)

    def test_encrypted_pdf_is_rejected_with_clear_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "encrypted.pdf"
            document = pymupdf.open()
            document.new_page().insert_text((72, 72), "Protected content")
            document.save(
                pdf_path,
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="owner",
                user_pw="user",
            )
            document.close()

            with self.assertRaisesRegex(
                ValueError,
                "Encrypted PDF is not supported",
            ):
                extract_pdf_text(pdf_path)

    def test_blank_pdf_has_empty_page(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "blank.pdf"
            document = pymupdf.open()
            document.new_page()
            document.save(pdf_path)
            document.close()

            result = extract_pdf_text(pdf_path)

            self.assertEqual(result["total_pages"], 1)
            self.assertTrue(result["pages"][0]["is_empty"])
            self.assertEqual(result["pages"][0]["text"], "")

    def test_multi_page_pdf_preserves_page_numbers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / "multipage.pdf"
            document = pymupdf.open()
            document.new_page().insert_text((72, 72), "First page")
            document.new_page().insert_text((72, 72), "Second page")
            document.save(pdf_path)
            document.close()

            result = extract_pdf_text(pdf_path)

            self.assertEqual(result["total_pages"], 2)
            self.assertEqual(
                [page["page_number"] for page in result["pages"]],
                [1, 2],
            )
            self.assertIn("First page", result["pages"][0]["text"])
            self.assertIn("Second page", result["pages"][1]["text"])

    def test_directory_with_pdf_extension_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir) / "directory.pdf"
            directory.mkdir()

            with self.assertRaises(ValueError):
                extract_pdf_text(directory)


if __name__ == "__main__":
    unittest.main()
