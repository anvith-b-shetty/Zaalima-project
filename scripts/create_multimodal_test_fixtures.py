from pathlib import Path
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_IMAGE = ROOT / "tests" / "fixture_image.png"

FIXTURE_IMAGE.parent.mkdir(parents=True, exist_ok=True)

# Create a small embedded PNG image.
pix = pymupdf.Pixmap(
    pymupdf.csRGB,
    pymupdf.IRect(0, 0, 120, 80),
    0
)
pix.clear_with(210)
pix.save(FIXTURE_IMAGE)

def add_image(page):
    page.insert_image(
        pymupdf.Rect(60, 420, 240, 540),
        filename=str(FIXTURE_IMAGE)
    )

def add_table(page):
    headers = [
        "Sample ID",
        "Temperature (C)",
        "pH",
        "Enzyme Activity (U/mL)"
    ]

    rows = [
        ["S-001", "20", "6.5", "12.4"],
        ["S-002", "25", "6.5", "18.7"],
        ["S-003", "30", "7.0", "22.1"],
        ["S-004", "35", "7.0", "27.5"],
        ["S-005", "40", "7.5", "31.2"],
    ]

    data = [headers] + rows
    x_positions = [50, 150, 280, 350, 530]
    y_start = 150
    row_height = 35

    for x in x_positions:
        page.draw_line(
            (x, y_start),
            (x, y_start + row_height * len(data)),
            color=(0, 0, 0),
            width=1
        )

    for row_index in range(len(data) + 1):
        y = y_start + row_index * row_height
        page.draw_line(
            (50, y), (530, y),
            color=(0, 0, 0),
            width=1
        )

    for row_index, row in enumerate(data):
        for col_index, value in enumerate(row):
            page.insert_text(
                (
                    x_positions[col_index] + 5,
                    y_start + row_index * row_height + 22
                ),
                value,
                fontsize=9
            )

# 1. Table-only PDF.
doc = pymupdf.open()
page = doc.new_page()
add_table(page)
doc.save(ROOT / "sample_with_tables.pdf")
doc.close()

# 2. Image-only PDF with two pages.
doc = pymupdf.open()
for _ in range(2):
    page = doc.new_page()
    add_image(page)
doc.save(ROOT / "sample_with_images.pdf")
doc.close()

# 3. Combined scientific PDF with two pages.
doc = pymupdf.open()
doc.set_metadata({
    "title": "Scientific Multimodal Test",
    "author": "Project Test Fixture"
})

page = doc.new_page()
page.insert_text(
    (60, 80),
    "Scientific Experiment Results",
    fontsize=16
)
page.insert_text(
    (60, 110),
    "Scientific observations and experimental measurements.",
    fontsize=10
)
add_image(page)
add_table(page)

page = doc.new_page()
page.insert_text(
    (60, 80),
    "Additional Scientific Observations",
    fontsize=14
)
add_image(page)

doc.save(ROOT / "combined_scientific_test.pdf")
doc.close()

FIXTURE_IMAGE.unlink(missing_ok=True)

print("Created all three PDF fixtures:")
for name in (
    "sample_with_tables.pdf",
    "sample_with_images.pdf",
    "combined_scientific_test.pdf"
):
    path = ROOT / name
    print(f"{name}: {path.stat().st_size} bytes")
