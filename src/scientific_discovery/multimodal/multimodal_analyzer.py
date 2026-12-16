import json
from pathlib import Path


def _count_page_images(figure_page):
    return sum(
        1
        for image in figure_page.get("images", [])
        if "error" not in image
    )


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
    elif data_type == "table":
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

    for page in data["pages"]:
        if not isinstance(page, dict):
            raise ValueError(
                f"{data_type.capitalize()} JSON page entries must be objects."
            )
        page_number = page.get("page_number")
        if (
            isinstance(page_number, bool)
            or not isinstance(page_number, int)
            or not 1 <= page_number <= data["total_pages"]
        ):
            raise ValueError(
                f"{data_type.capitalize()} JSON has an invalid page_number."
            )
        if data_type == "text" and "text" in page:
            if not isinstance(page["text"], str):
                raise ValueError(
                    "Text JSON page text must be a string."
                )
        collection_field = {
            "figure": "images",
            "table": "tables",
        }.get(data_type)
        if collection_field is not None and collection_field in page:
            if not isinstance(page[collection_field], list):
                raise ValueError(
                    f"{data_type.capitalize()} JSON page "
                    f"'{collection_field}' must be a list."
                )
            if any(
                not isinstance(item, dict)
                for item in page[collection_field]
            ):
                raise ValueError(
                    f"{data_type.capitalize()} JSON "
                    f"'{collection_field}' entries must be objects."
                )

    if data_type in ("figure", "table"):
        collection_field = "images" if data_type == "figure" else "tables"
        count_field = "total_images" if data_type == "figure" else "total_tables"
        page_count_field = (
            "image_count" if data_type == "figure" else "table_count"
        )

        total_items = 0
        for page in data["pages"]:
            item_count = (
                _count_page_images(page)
                if data_type == "figure"
                else len(page.get(collection_field, []))
            )
            declared_page_count = page.get(page_count_field, item_count)
            if (
                isinstance(declared_page_count, bool)
                or not isinstance(declared_page_count, int)
                or declared_page_count != item_count
            ):
                raise ValueError(
                    f"{data_type.capitalize()} JSON page "
                    f"{page['page_number']} has a {page_count_field} value "
                    "that does not match its contents."
                )
            total_items += item_count

        declared_total = data[count_field]
        if (
            isinstance(declared_total, bool)
            or not isinstance(declared_total, int)
            or declared_total != total_items
        ):
            raise ValueError(
                f"{data_type.capitalize()} JSON {count_field} value does "
                "not match its page contents."
            )

    return data


def _index_pages(data, data_type):
    pages = {}
    for page in data["pages"]:
        page_number = page["page_number"]
        if page_number in pages:
            raise ValueError(
                f"{data_type.capitalize()} JSON contains duplicate page "
                f"number {page_number}."
            )
        pages[page_number] = page
    return pages


def _page_images(figure_page, output_directory, page_number):
    images = []
    for image in figure_page.get("images", []):
        image_record = dict(image)
        image_record["page_number"] = page_number
        if "path" not in image_record and image_record.get("filename"):
            image_record["path"] = str(
                Path(output_directory or "") / image_record["filename"]
            )
        images.append(image_record)
    return images


def analyze_multimodal_data(
    figure_json_path,
    table_json_path,
    output_path=None,
    text_json_path=None,
):
    """
    Combine PDF text, figure and table extraction results page by page.

    The text input is optional to preserve compatibility with existing
    figure-and-table analysis calls.
    """

    figure_path = Path(figure_json_path)
    table_path = Path(table_json_path)
    text_path = Path(text_json_path) if text_json_path is not None else None

    if not figure_path.is_file():
        raise FileNotFoundError(f"Figure JSON not found: {figure_path}")

    if not table_path.is_file():
        raise FileNotFoundError(f"Table JSON not found: {table_path}")

    figure_data = load_extraction_json(figure_path, "figure")
    table_data = load_extraction_json(table_path, "table")
    text_data = None
    if text_path is not None:
        if not text_path.is_file():
            raise FileNotFoundError(f"Text JSON not found: {text_path}")
        text_data = load_extraction_json(text_path, "text")

    if figure_data["filename"] != table_data["filename"]:
        raise ValueError("Both extraction files must belong to the same PDF.")

    if figure_data["total_pages"] != table_data["total_pages"]:
        raise ValueError("Page counts do not match.")

    if text_data is not None:
        if (
            text_data["filename"] != figure_data["filename"]
            or text_data["total_pages"] != figure_data["total_pages"]
        ):
            raise ValueError(
                "Text extraction must belong to the same PDF and have the "
                "same page count."
            )

    figure_pages = _index_pages(figure_data, "figure")
    table_pages = _index_pages(table_data, "table")
    text_pages = (
        _index_pages(text_data, "text")
        if text_data is not None
        else {}
    )

    combined_pages = []

    for page_number in range(1, figure_data["total_pages"] + 1):
        figure_page = figure_pages.get(page_number, {})
        table_page = table_pages.get(page_number, {})
        text_page = text_pages.get(page_number, {})
        text = text_page.get("text", "")
        text_is_empty = text_page.get("is_empty", not bool(text))
        images = _page_images(
            figure_page,
            figure_data.get("output_directory"),
            page_number,
        )
        image_count = _count_page_images(figure_page)
        tables = []
        for table in table_page.get("tables", []):
            table_record = dict(table)
            table_record["page_number"] = page_number
            tables.append(table_record)

        combined_pages.append({
            "page_number": page_number,
            "text": text,
            "text_is_empty": text_is_empty,
            "is_empty": not text.strip() and image_count == 0 and not tables,
            "image_count": image_count,
            "images": images,
            "table_count": len(tables),
            "tables": tables,
        })

    result = {
        "filename": figure_data["filename"],
        "total_pages": figure_data["total_pages"],
        "total_images": sum(page["image_count"] for page in combined_pages),
        "total_tables": sum(page["table_count"] for page in combined_pages),
        "pages": combined_pages
    }
    if text_data is not None:
        result["metadata"] = text_data.get("metadata", {})
    result["source_document"] = {
        "filename": figure_data["filename"],
        "total_pages": figure_data["total_pages"],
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