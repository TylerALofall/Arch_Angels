"""
mapper.py – Reads three source formats (CSV, JSON, pipe-delimited TXT) and
maps them into a single unified XML output of exhibit blocks suitable for
filing in the United States Court of Appeals for the Ninth Circuit.

Usage
-----
    python mapper.py [--csv FILE] [--json FILE] [--txt FILE]
                     [--output FILE] [--case-number NUMBER]

Each source file must contain the following fields (column headers for CSV/TXT,
object keys for JSON):

    exhibit_number  – exhibit identifier (e.g. "1", "A", "I")
    title           – document title
    date            – document date (ISO-8601 preferred: YYYY-MM-DD)
    description     – brief description of the exhibit
    doc_type        – document type (e.g. "Transcript", "Expert Report")
    bates_number    – Bates-stamp number or range
    pages           – page count or page range
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.dom import minidom

COURT = "United States Court of Appeals for the Ninth Circuit"

# Canonical field names expected in every record.
REQUIRED_FIELDS = [
    "exhibit_number",
    "title",
    "date",
    "description",
    "doc_type",
    "bates_number",
    "pages",
]


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------

def read_csv(filepath: str) -> list[dict]:
    """Return a list of exhibit dicts read from a CSV file."""
    records = []
    with open(filepath, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            records.append({k.strip(): v.strip() for k, v in row.items()})
    return records


def read_json(filepath: str) -> list[dict]:
    """Return a list of exhibit dicts read from a JSON file.

    Accepts either a JSON array of objects or a single JSON object.
    """
    with open(filepath, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = [data]
    return [{k.strip(): str(v).strip() for k, v in record.items()} for record in data]


def read_txt(filepath: str, delimiter: str = "|") -> list[dict]:
    """Return a list of exhibit dicts read from a pipe-delimited TXT file.

    The first non-empty line is treated as the header row.
    """
    records = []
    with open(filepath, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        for row in reader:
            records.append({k.strip(): v.strip() for k, v in row.items()})
    return records


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

def normalize(records: list[dict]) -> list[dict]:
    """Validate and normalize a list of raw exhibit dicts.

    Raises ValueError if a required field is missing from any record.
    Returns the validated records unchanged (values are already stripped by
    the readers).
    """
    normalized = []
    for idx, record in enumerate(records):
        missing = [f for f in REQUIRED_FIELDS if f not in record]
        if missing:
            raise ValueError(
                f"Record {idx + 1} is missing required field(s): {', '.join(missing)}"
            )
        normalized.append({field: record[field] for field in REQUIRED_FIELDS})
    return normalized


# ---------------------------------------------------------------------------
# XML output
# ---------------------------------------------------------------------------

def build_xml(
    exhibits: list[dict],
    case_number: str = "",
    court: str = COURT,
) -> ET.Element:
    """Build and return an ElementTree root element for the exhibit list."""
    root = ET.Element("ExhibitList")
    root.set("court", court)
    if case_number:
        root.set("caseNumber", case_number)

    for exhibit in exhibits:
        ex_el = ET.SubElement(root, "Exhibit")
        ex_el.set("id", exhibit["exhibit_number"])

        ET.SubElement(ex_el, "ExhibitNumber").text = exhibit["exhibit_number"]
        ET.SubElement(ex_el, "Title").text = exhibit["title"]
        ET.SubElement(ex_el, "Date").text = exhibit["date"]
        ET.SubElement(ex_el, "Description").text = exhibit["description"]
        ET.SubElement(ex_el, "DocType").text = exhibit["doc_type"]
        ET.SubElement(ex_el, "BatesNumber").text = exhibit["bates_number"]
        ET.SubElement(ex_el, "Pages").text = exhibit["pages"]

    return root


def to_xml_string(root: ET.Element) -> str:
    """Serialize an ElementTree element to a pretty-printed XML string."""
    raw = ET.tostring(root, encoding="unicode")
    reparsed = minidom.parseString(raw)
    return reparsed.toprettyxml(indent="  ", encoding=None)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Map CSV, JSON, and TXT exhibit sources to unified Ninth Circuit XML."
    )
    parser.add_argument("--csv", metavar="FILE", help="Path to CSV source file")
    parser.add_argument("--json", metavar="FILE", help="Path to JSON source file")
    parser.add_argument("--txt", metavar="FILE", help="Path to pipe-delimited TXT source file")
    parser.add_argument(
        "--output", metavar="FILE", default="-",
        help="Output file path (default: stdout)"
    )
    parser.add_argument(
        "--case-number", metavar="NUMBER", default="",
        help="Ninth Circuit case number to embed in the XML (optional)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    all_records: list[dict] = []

    if args.csv:
        all_records.extend(read_csv(args.csv))
    if args.json:
        all_records.extend(read_json(args.json))
    if args.txt:
        all_records.extend(read_txt(args.txt))

    if not all_records:
        print(
            "error: at least one source file must be specified (--csv, --json, or --txt)",
            file=sys.stderr,
        )
        return 1

    try:
        exhibits = normalize(all_records)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    root = build_xml(exhibits, case_number=args.case_number)
    xml_output = to_xml_string(root)

    if args.output == "-":
        print(xml_output, end="")
    else:
        Path(args.output).write_text(xml_output, encoding="utf-8")
        print(f"Written to {args.output}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
