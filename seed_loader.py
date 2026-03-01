"""
seed_loader.py – Loads XML seed-facts files and re-emits them as well-formed
ExhibitList XML documents for the United States Court of Appeals for the
Ninth Circuit.

An XML seed-facts file is a pre-loaded <ExhibitList> document (see
.copilot_instructions.md for the canonical schema).  This module reads every
<Exhibit> element from such a file, validates the seven required fields, and
writes the result back out as pretty-printed XML — optionally embedding a
Ninth Circuit case number in the root element.

Usage
-----
    python seed_loader.py --seed FILE [--output FILE] [--case-number NUMBER]
"""

import argparse
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.dom import minidom

COURT = "United States Court of Appeals for the Ninth Circuit"

# Canonical field names and their corresponding XML element names.
FIELD_TO_ELEMENT: dict[str, str] = {
    "exhibit_number": "ExhibitNumber",
    "title": "Title",
    "date": "Date",
    "description": "Description",
    "doc_type": "DocType",
    "bates_number": "BatesNumber",
    "pages": "Pages",
}

REQUIRED_FIELDS: list[str] = list(FIELD_TO_ELEMENT.keys())


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def load_seed_facts(filepath: str) -> list[dict]:
    """Parse an XML seed-facts file and return a list of exhibit dicts.

    Each dict contains exactly the seven canonical field keys.  Values are
    stripped of leading/trailing whitespace.

    Raises
    ------
    ValueError
        If a required XML element is missing from any <Exhibit> block.
    ET.ParseError
        If the file is not well-formed XML.
    """
    tree = ET.parse(filepath)
    root = tree.getroot()

    records: list[dict] = []
    for idx, exhibit_el in enumerate(root.findall("Exhibit")):
        record: dict[str, str] = {}
        missing: list[str] = []
        for field, element_name in FIELD_TO_ELEMENT.items():
            el = exhibit_el.find(element_name)
            if el is None or el.text is None:
                missing.append(field)
            else:
                record[field] = el.text.strip()
        if missing:
            raise ValueError(
                f"Exhibit {idx + 1} is missing required element(s): "
                + ", ".join(f"<{FIELD_TO_ELEMENT[f]}>" for f in missing)
            )
        records.append(record)
    return records


# ---------------------------------------------------------------------------
# Emitter
# ---------------------------------------------------------------------------

def build_xml(
    exhibits: list[dict],
    case_number: str = "",
    court: str = COURT,
) -> ET.Element:
    """Build and return an ElementTree root element for the exhibit list.

    Parameters
    ----------
    exhibits:
        List of exhibit dicts, each containing the seven required fields.
    case_number:
        Optional Ninth Circuit case number to embed as the ``caseNumber``
        attribute on the root element.
    court:
        Court name embedded as the ``court`` attribute on the root element.
    """
    root = ET.Element("ExhibitList")
    root.set("court", court)
    if case_number:
        root.set("caseNumber", case_number)

    for exhibit in exhibits:
        ex_el = ET.SubElement(root, "Exhibit")
        ex_el.set("id", exhibit["exhibit_number"])

        for field, element_name in FIELD_TO_ELEMENT.items():
            ET.SubElement(ex_el, element_name).text = exhibit[field]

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
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Load XML seed facts and re-emit as Ninth Circuit ExhibitList XML."
    )
    parser.add_argument(
        "--seed", metavar="FILE", required=True,
        help="Path to the XML seed-facts file to load"
    )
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
    """Entry point for the seed_loader CLI.

    Returns 0 on success, 1 on error.
    """
    args = parse_args(argv)

    try:
        exhibits = load_seed_facts(args.seed)
    except ET.ParseError as exc:
        print(f"error: could not parse XML seed file: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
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
