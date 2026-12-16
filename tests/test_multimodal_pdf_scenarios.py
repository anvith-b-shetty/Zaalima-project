import hashlib
import tempfile
import unittest
from pathlib import Path

import pymupdf

from src.scientific_discovery.ingestion.pdf_extractor import extract_pdf_text
from src.scientific_discovery.multimodal.figure_extractor import (
    extract_pdf_images,
)
from src.scientific_discovery.multimodal.multimodal_analyzer import (
    analyze_multimodal_data,
)
from src.scientific_discovery.multimodal.table_extractor import extract_tables


def _insert_table(page, x, y, column_widths, headers, rows):
    table_rows = [headers] + rows
    table_width = sum(column_widths)
    table_height = len(table_rows) * 24
    x_positions = [x]
    for width in column_widths:
        x_positions.append(x_positions[-1] + width)

    for x_position in x_positions:
        page.draw_line(
            (x_position, y),
            (x_position, y + table_height),
            color=(0, 0, 0),
            width=0.7,
        )
    for row_number in range(len(table_rows) + 1):
        y_position = y + row_number * 24
        page.draw_line(
            (x, y_position),
            (x + table_width, y_position),
            color=(0, 0, 0),
            width=0.7,
        )

    for row_number, row in enumerate(table_rows):
        for column_number, value in enumerate(row):
            page.insert_text(
                (
                    x_positions[column_number] + 4,
                    y + row_number * 24 + 16,
                ),
                str(value),
                fontsize=9,
            )


def _create_scanned_page_image():
    source = pymupdf.open()
    page = source.new_page(width=600, height=800)
    page.insert_text((60, 100), "Scanned study result", fontsize=18)
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
    image_bytes = pixmap.tobytes("png")
    source.close()
    return image_bytes


def _create_research_pdf(pdf_path):
    document = pymupdf.open()

    first_page = document.new_page(width=600, height=800)
    first_page.insert_text(
        (40, 40),
        "Study overview: response measured in triplicate.",
    )
    _insert_table(
        first_page,
        40,
        90,
        [90, 120, 120],
        ["Sample ID", "Dose (mg)", "Response (%)"],
        [
            ["S-001", "0.25", "12.4"],
            ["S-002", "1,250.50", "87.6%"],
        ],
    )
    _insert_table(
        first_page,
        40,
        220,
        [100, 100],
        ["Metric", "Value"],
        [
            ["pH", "6.5"],
            ["Ratio", "1:2.5"],
        ],
    )

    for color, rectangle in (
        (0xFF0000, (400, 80, 480, 140)),
        (0x0000FF, (490, 80, 570, 140)),
    ):
        pixmap = pymupdf.Pixmap(
            pymupdf.csRGB,
            pymupdf.IRect(0, 0, 20, 20),
            0,
        )
        pixmap.clear_with(color)
        first_page.insert_image(
            pymupdf.Rect(*rectangle),
            stream=pixmap.tobytes("png"),
        )

    scanned_page = document.new_page(width=600, height=800)
    scanned_page.insert_image(
        pymupdf.Rect(0, 0, 600, 800),
        stream=_create_scanned_page_image(),
    )

    text_page = document.new_page(width=600, height=800)
    text_page.insert_text((40, 40), "Discussion: results were reproducible.")
    document.new_page(width=600, height=800)

    document.save(pdf_path)
    document.close()


class MultimodalPdfScenarioTests(unittest.TestCase):
    def test_extracts_and_combines_varied_scientific_pdf_content(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            pdf_path = temp / "generated_research.pdf"
            image_dir = temp / "images"
            table_path = temp / "tables.json"
            _create_research_pdf(pdf_path)

            text = extract_pdf_text(pdf_path)
            figures = extract_pdf_images(pdf_path, image_dir)
            tables = extract_tables(pdf_path, table_path)
            combined = analyze_multimodal_data(
                temp / "generated_research_images_extracted.json",
                table_path,
                temp / "combined.json",
                text_json_path=temp / "generated_research_extracted.json",
            )

            self.assertEqual(text["total_pages"], 4)
            self.assertEqual(
                [page["page_number"] for page in text["pages"]],
                [1, 2, 3, 4],
            )
            self.assertIn("Study overview", text["pages"][0]["text"])
            self.assertEqual(text["pages"][1]["text"], "")
            self.assertIn("Discussion", text["pages"][2]["text"])
            self.assertTrue(text["pages"][3]["is_empty"])

            self.assertEqual(figures["total_images"], 3)
            first_page_images = figures["pages"][0]["images"]
            self.assertEqual(figures["pages"][0]["page_number"], 1)
            self.assertEqual(len(first_page_images), 2)
            for image, expected_box in zip(
                first_page_images,
                ((410.0, 80.0, 470.0, 140.0), (500.0, 80.0, 560.0, 140.0)),
            ):
                for coordinate, expected in zip(
                    image["bounding_boxes"][0],
                    expected_box,
                ):
                    self.assertAlmostEqual(coordinate, expected, places=2)
            all_images = [
                (page, image)
                for page in figures["pages"]
                for image in page["images"]
            ]
            self.assertEqual(
                [page["image_count"] for page in figures["pages"]],
                [2, 1, 0, 0],
            )
            self.assertEqual(len({image["path"] for _, image in all_images}), 3)
            self.assertEqual(
                len({
                    hashlib.sha256(Path(image["path"]).read_bytes()).digest()
                    for _, image in all_images
                }),
                3,
            )
            for page, image in all_images:
                with self.subTest(image=image["filename"]):
                    self.assertTrue(Path(image["path"]).is_file())
                    self.assertGreater(image["width"], 0)
                    self.assertGreater(image["height"], 0)
                    self.assertGreater(image["size_bytes"], 0)
                    self.assertEqual(image["format"], "png")
                    self.assertEqual(image["placement_count"], 1)
                    self.assertEqual(len(image["bounding_boxes"]), 1)
                    self.assertEqual(image["page_number"], page["page_number"])
            scanned_box = figures["pages"][1]["images"][0]["bounding_boxes"][0]
            for coordinate, expected in zip(
                scanned_box,
                (0.0, 0.0, 600.0, 800.0),
            ):
                self.assertAlmostEqual(coordinate, expected, places=2)

            self.assertEqual(tables["total_pages"], 4)
            self.assertEqual(tables["total_tables"], 2)
            self.assertEqual(
                [page["table_count"] for page in tables["pages"]],
                [2, 0, 0, 0],
            )
            first_table, second_table = tables["pages"][0]["tables"]
            self.assertEqual(first_table["page_number"], 1)
            self.assertEqual(
                first_table["headers"],
                ["Sample ID", "Dose (mg)", "Response (%)"],
            )
            self.assertEqual(first_table["column_count"], 3)
            self.assertEqual(
                first_table["rows"],
                [
                    ["S-001", "0.25", "12.4"],
                    ["S-002", "1,250.50", "87.6%"],
                ],
            )
            self.assertEqual(
                second_table["headers"],
                ["Metric", "Value"],
            )
            self.assertEqual(second_table["column_count"], 2)
            self.assertEqual(
                second_table["rows"],
                [["pH", "6.5"], ["Ratio", "1:2.5"]],
            )

            self.assertEqual(combined["total_images"], 3)
            self.assertEqual(combined["total_tables"], 2)
            self.assertEqual(
                [page["page_number"] for page in combined["pages"]],
                [1, 2, 3, 4],
            )
            self.assertEqual(combined["pages"][0]["image_count"], 2)
            self.assertEqual(combined["pages"][0]["table_count"], 2)
            self.assertIn("Study overview", combined["pages"][0]["text"])
            self.assertFalse(combined["pages"][0]["is_empty"])
            self.assertEqual(combined["pages"][1]["text"], "")
            self.assertTrue(combined["pages"][1]["text_is_empty"])
            self.assertEqual(combined["pages"][1]["image_count"], 1)
            self.assertFalse(combined["pages"][1]["is_empty"])
            self.assertIn("Discussion", combined["pages"][2]["text"])
            self.assertTrue(combined["pages"][3]["is_empty"])
            self.assertTrue((temp / "combined.json").is_file())


if __name__ == "__main__":
    unittest.main()
