import json
from pathlib import Path


def load_extraction_json(path, data_type):
    """Load and validate the required top-level extraction fields."""

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Malformed {data_type} JSON: {path}"
        ) from error

    if not isinstance(data, dict):
        raise ValueError(f"{data_type} JSON must contain an object.")

    required_fields = ["filename", "total_pages", "pages"]
    if data_type == "figure":
        required_fields.append("total_images")
    else:
        required_fields.append("total_tables")

    missing_fields = [
        field for field in required_fields
        if field not in data
    ]
    if missing_fields:
        raise ValueError(
            f"{data_type.capitalize()} JSON is missing required fields: "
            f"{', '.join(missing_fields)}."
        )

    if not isinstance(data["filename"], str):
        raise ValueError(f"{data_type.capitalize()} JSON has an invalid filename.")

    if (
        isinstance(data["total_pages"], bool)
        or not isinstance(data["total_pages"], int)
        or data["total_pages"] < 0
    ):
        raise ValueError(
            f"{data_type.capitalize()} JSON has an invalid total_pages value."
        )

    if not isinstance(data["pages"], list):
        raise ValueError(
            f"{data_type.capitalize()} JSON 'pages' must be a list."
        )

    return data


def analyze_multimodal_data(figure_json_path, table_json_path, output_path=None):
    """
    Combine figure and table extraction results page by page.
    """

    figure_path = Path(figure_json_path)
    table_path = Path(table_json_path)

    if not figure_path.is_file():
        raise FileNotFoundError(f"Figure JSON not found: {figure_path}")

    if not table_path.is_file():
        raise FileNotFoundError(f"Table JSON not found: {table_path}")

    figure_data = load_extraction_json(figure_path, "figure")
    table_data = load_extraction_json(table_path, "table")

    if figure_data["filename"] != table_data["filename"]:
        raise ValueError("Both extraction files must belong to the same PDF.")

    if figure_data["total_pages"] != table_data["total_pages"]:
        raise ValueError("Page counts do not match.")

    figure_pages = {
        page["page_number"]: page
        for page in figure_data["pages"]
    }

    table_pages = {
        page["page_number"]: page
        for page in table_data["pages"]
    }

    combined_pages = []

    for page_number in range(1, figure_data["total_pages"] + 1):
        figure_page = figure_pages.get(page_number, {})
        table_page = table_pages.get(page_number, {})

        combined_pages.append({
            "page_number": page_number,
            "image_count": figure_page.get("image_count", 0),
            "images": figure_page.get("images", []),
            "table_count": table_page.get("table_count", 0),
            "tables": table_page.get("tables", [])
        })

    result = {
        "filename": figure_data["filename"],
        "total_pages": figure_data["total_pages"],
        "total_images": figure_data["total_images"],
        "total_tables": table_data["total_tables"],
        "pages": combined_pages
    }

    if output_path is None:
        output_path = figure_path.parent / (
            Path(figure_data["filename"]).stem + "_multimodal_analysis.json"
        )
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, indent=4, ensure_ascii=False)

    print("Multimodal analysis completed!")
    print(f"Total pages: {result['total_pages']}")
    print(f"Total images: {result['total_images']}")
    print(f"Total tables: {result['total_tables']}")
    print(f"JSON saved at: {output_path}")

    return result