import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text
from src.scientific_discovery.multimodal.figure_extractor import extract_pdf_images
from src.scientific_discovery.multimodal.multimodal_analyzer import (
    analyze_multimodal_data,
)
from src.scientific_discovery.multimodal.table_extractor import extract_tables


class MultimodalAnalyzerTests(unittest.TestCase):
    def test_integrates_text_figures_and_tables_from_same_pdf(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            pdf_path = temp / "combined_scientific_test.pdf"
            shutil.copy("combined_scientific_test.pdf", pdf_path)

            extract_pdf_text(pdf_path)
            extract_pdf_images(pdf_path, temp / "images")
            extract_tables(pdf_path, temp / "tables.json")
            output_path = temp / "combined.json"

            result = analyze_multimodal_data(
                temp / "combined_scientific_test_images_extracted.json",
                temp / "tables.json",
                output_path,
                text_json_path=temp / "combined_scientific_test_extracted.json",
            )

            self.assertEqual(result["filename"], "combined_scientific_test.pdf")
            self.assertEqual(
                result["source_document"]["filename"],
                "combined_scientific_test.pdf",
            )
            self.assertEqual(result["total_pages"], 2)
            self.assertTrue(result["metadata"])
            self.assertIn("Scientific", result["pages"][0]["text"])
            self.assertFalse(result["pages"][0]["is_empty"])
            self.assertEqual(result["pages"][0]["image_count"], 1)
            self.assertEqual(result["pages"][0]["images"][0]["page_number"], 1)
            self.assertTrue(Path(result["pages"][0]["images"][0]["path"]).is_file())
            self.assertEqual(result["pages"][0]["table_count"], 1)
            self.assertEqual(
                result["pages"][0]["tables"][0]["headers"],
                [
                    "Sample ID",
                    "Temperature (C)",
                    "pH",
                    "Enzyme Activity (U/mL)",
                ],
            )
            self.assertEqual(result["pages"][1]["image_count"], 1)
            self.assertEqual(result["pages"][1]["table_count"], 0)
            self.assertTrue(output_path.is_file())

    def test_combines_figures_and_tables_by_page(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"
            output_path = temp / "combined.json"

            figure_data = {
                "filename": "paper.pdf",
                "total_pages": 2,
                "total_images": 1,
                "pages": [
                    {
                        "page_number": 1,
                        "image_count": 1,
                        "images": [{"image_id": "fig-1"}],
                    },
                    {
                        "page_number": 2,
                        "image_count": 0,
                        "images": [],
                    },
                ],
            }

            table_data = {
                "filename": "paper.pdf",
                "total_pages": 2,
                "total_tables": 1,
                "pages": [
                    {
                        "page_number": 1,
                        "table_count": 0,
                        "tables": [],
                    },
                    {
                        "page_number": 2,
                        "table_count": 1,
                        "tables": [{"table_id": "table-1"}],
                    },
                ],
            }

            figure_path.write_text(
                json.dumps(figure_data), encoding="utf-8"
            )
            table_path.write_text(
                json.dumps(table_data), encoding="utf-8"
            )

            result = analyze_multimodal_data(
                figure_path, table_path, output_path
            )

            self.assertEqual(result["total_pages"], 2)
            self.assertEqual(result["pages"][0]["image_count"], 1)
            self.assertEqual(result["pages"][1]["table_count"], 1)
            self.assertTrue(output_path.is_file())

    def test_rejects_different_pdf_filenames(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"

            figure_data = {
                "filename": "paper_a.pdf",
                "total_pages": 1,
                "total_images": 0,
                "pages": [],
            }
            table_data = {
                "filename": "paper_b.pdf",
                "total_pages": 1,
                "total_tables": 0,
                "pages": [],
            }

            figure_path.write_text(
                json.dumps(figure_data), encoding="utf-8"
            )
            table_path.write_text(
                json.dumps(table_data), encoding="utf-8"
            )

            with self.assertRaises(ValueError):
                analyze_multimodal_data(figure_path, table_path)

    def test_rejects_malformed_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"
            figure_path.write_text("{not-json", encoding="utf-8")
            table_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                "Malformed figure JSON",
            ):
                analyze_multimodal_data(figure_path, table_path)

    def test_rejects_missing_required_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"

            figure_path.write_text(
                json.dumps({"filename": "paper.pdf"}),
                encoding="utf-8",
            )
            table_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 1,
                    "total_tables": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                ValueError,
                "missing required fields",
            ):
                analyze_multimodal_data(figure_path, table_path)

    def test_rejects_page_count_mismatch(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"

            figure_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 2,
                    "total_images": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )
            table_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 1,
                    "total_tables": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                ValueError,
                "Page counts do not match",
            ):
                analyze_multimodal_data(figure_path, table_path)

    def test_rejects_text_from_another_pdf(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"
            text_path = temp / "text.json"
            figure_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 1,
                    "total_images": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )
            table_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 1,
                    "total_tables": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )
            text_path.write_text(
                json.dumps({
                    "filename": "another.pdf",
                    "total_pages": 1,
                    "pages": [],
                }),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "same PDF"):
                analyze_multimodal_data(
                    figure_path,
                    table_path,
                    text_json_path=text_path,
                )

    def test_missing_page_entries_default_to_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"
            output_path = temp / "combined.json"

            figure_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 2,
                    "total_images": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )
            table_path.write_text(
                json.dumps({
                    "filename": "paper.pdf",
                    "total_pages": 2,
                    "total_tables": 0,
                    "pages": [],
                }),
                encoding="utf-8",
            )

            result = analyze_multimodal_data(
                figure_path,
                table_path,
                output_path,
            )

            self.assertEqual(len(result["pages"]), 2)
            self.assertEqual(result["pages"][0]["image_count"], 0)
            self.assertEqual(result["pages"][1]["tables"], [])
            self.assertTrue(output_path.is_file())

    def test_rejects_extraction_counts_that_disagree_with_page_contents(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            figure_path = temp / "figures.json"
            table_path = temp / "tables.json"

            cases = (
                (
                    "page image_count",
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_images": 0,
                        "pages": [{
                            "page_number": 1,
                            "image_count": 1,
                            "images": [],
                        }],
                    },
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_tables": 0,
                        "pages": [],
                    },
                    "image_count value",
                ),
                (
                    "total images",
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_images": 1,
                        "pages": [{
                            "page_number": 1,
                            "image_count": 0,
                            "images": [],
                        }],
                    },
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_tables": 0,
                        "pages": [],
                    },
                    "total_images value",
                ),
                (
                    "table count",
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_images": 0,
                        "pages": [],
                    },
                    {
                        "filename": "paper.pdf",
                        "total_pages": 1,
                        "total_tables": 1,
                        "pages": [{
                            "page_number": 1,
                            "table_count": 0,
                            "tables": [],
                        }],
                    },
                    "total_tables value",
                ),
            )

            for name, figure_data, table_data, expected_error in cases:
                with self.subTest(name=name):
                    figure_path.write_text(
                        json.dumps(figure_data),
                        encoding="utf-8",
                    )
                    table_path.write_text(
                        json.dumps(table_data),
                        encoding="utf-8",
                    )

                    with self.assertRaisesRegex(ValueError, expected_error):
                        analyze_multimodal_data(figure_path, table_path)


if __name__ == "__main__":
    unittest.main()
