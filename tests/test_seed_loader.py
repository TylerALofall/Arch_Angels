"""Tests for seed_loader.py"""

import os
import sys
import tempfile
import textwrap
import unittest
from xml.etree import ElementTree as ET

# Ensure the repo root is on the path so seed_loader can be imported directly.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import seed_loader


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_temp(suffix: str, content: str) -> str:
    """Write *content* to a temp file with the given suffix and return its path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


def _sample_xml(exhibits: list[dict], case_number: str = "") -> str:
    """Return a minimal ExhibitList XML string for *exhibits*."""
    case_attr = f' caseNumber="{case_number}"' if case_number else ""
    lines = [
        '<?xml version="1.0" ?>',
        f'<ExhibitList court="United States Court of Appeals for the Ninth Circuit"{case_attr}>',
    ]
    for ex in exhibits:
        lines.append(f'  <Exhibit id="{ex["exhibit_number"]}">')
        lines.append(f'    <ExhibitNumber>{ex["exhibit_number"]}</ExhibitNumber>')
        lines.append(f'    <Title>{ex["title"]}</Title>')
        lines.append(f'    <Date>{ex["date"]}</Date>')
        lines.append(f'    <Description>{ex["description"]}</Description>')
        lines.append(f'    <DocType>{ex["doc_type"]}</DocType>')
        lines.append(f'    <BatesNumber>{ex["bates_number"]}</BatesNumber>')
        lines.append(f'    <Pages>{ex["pages"]}</Pages>')
        lines.append('  </Exhibit>')
    lines.append('</ExhibitList>')
    return "\n".join(lines)


def _make_exhibit(**kwargs) -> dict:
    base = {
        "exhibit_number": "1",
        "title": "Test Title",
        "date": "2023-01-01",
        "description": "A test description",
        "doc_type": "Report",
        "bates_number": "B-001",
        "pages": "10",
    }
    base.update(kwargs)
    return base


# ---------------------------------------------------------------------------
# load_seed_facts tests
# ---------------------------------------------------------------------------

class TestLoadSeedFacts(unittest.TestCase):
    def test_loads_single_exhibit(self):
        xml = _sample_xml([_make_exhibit()])
        path = _write_temp(".xml", xml)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["exhibit_number"], "1")

    def test_loads_multiple_exhibits(self):
        exhibits = [
            _make_exhibit(exhibit_number="1"),
            _make_exhibit(exhibit_number="2", title="Second"),
            _make_exhibit(exhibit_number="3", title="Third"),
        ]
        xml = _sample_xml(exhibits)
        path = _write_temp(".xml", xml)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 3)
        self.assertEqual(records[1]["title"], "Second")
        self.assertEqual(records[2]["exhibit_number"], "3")

    def test_all_required_fields_returned(self):
        xml = _sample_xml([_make_exhibit()])
        path = _write_temp(".xml", xml)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        for field in seed_loader.REQUIRED_FIELDS:
            self.assertIn(field, records[0], f"Missing field: {field}")

    def test_strips_whitespace_from_values(self):
        xml = textwrap.dedent("""\
            <?xml version="1.0" ?>
            <ExhibitList court="Test Court">
              <Exhibit id="1">
                <ExhibitNumber>  1  </ExhibitNumber>
                <Title>  Padded Title  </Title>
                <Date>  2023-01-01  </Date>
                <Description>  A desc  </Description>
                <DocType>  Report  </DocType>
                <BatesNumber>  B-001  </BatesNumber>
                <Pages>  5  </Pages>
              </Exhibit>
            </ExhibitList>
        """)
        path = _write_temp(".xml", xml)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        self.assertEqual(records[0]["exhibit_number"], "1")
        self.assertEqual(records[0]["title"], "Padded Title")
        self.assertEqual(records[0]["pages"], "5")

    def test_missing_element_raises_value_error(self):
        xml = textwrap.dedent("""\
            <?xml version="1.0" ?>
            <ExhibitList court="Test Court">
              <Exhibit id="1">
                <ExhibitNumber>1</ExhibitNumber>
                <Title>Test</Title>
                <Date>2023-01-01</Date>
                <Description>Desc</Description>
                <DocType>Report</DocType>
                <!-- BatesNumber missing -->
                <Pages>5</Pages>
              </Exhibit>
            </ExhibitList>
        """)
        path = _write_temp(".xml", xml)
        try:
            with self.assertRaises(ValueError) as ctx:
                seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        self.assertIn("BatesNumber", str(ctx.exception))

    def test_malformed_xml_raises_parse_error(self):
        path = _write_temp(".xml", "<ExhibitList><Exhibit></ExhibitList>")
        try:
            with self.assertRaises(ET.ParseError):
                seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)

    def test_empty_exhibit_list(self):
        xml = '<?xml version="1.0" ?><ExhibitList court="Test Court"></ExhibitList>'
        path = _write_temp(".xml", xml)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        self.assertEqual(records, [])


# ---------------------------------------------------------------------------
# build_xml tests
# ---------------------------------------------------------------------------

class TestBuildXml(unittest.TestCase):
    def test_root_tag_is_exhibit_list(self):
        root = seed_loader.build_xml([_make_exhibit()])
        self.assertEqual(root.tag, "ExhibitList")

    def test_court_attribute_set(self):
        root = seed_loader.build_xml([_make_exhibit()])
        self.assertEqual(root.get("court"), seed_loader.COURT)

    def test_case_number_attribute_when_provided(self):
        root = seed_loader.build_xml([_make_exhibit()], case_number="24-99999")
        self.assertEqual(root.get("caseNumber"), "24-99999")

    def test_no_case_number_attribute_when_empty(self):
        root = seed_loader.build_xml([_make_exhibit()], case_number="")
        self.assertIsNone(root.get("caseNumber"))

    def test_exhibit_count_matches_input(self):
        exhibits = [_make_exhibit(exhibit_number=str(i)) for i in range(5)]
        root = seed_loader.build_xml(exhibits)
        self.assertEqual(len(root.findall("Exhibit")), 5)

    def test_exhibit_id_attribute(self):
        root = seed_loader.build_xml([_make_exhibit(exhibit_number="42")])
        ex = root.find("Exhibit")
        self.assertEqual(ex.get("id"), "42")

    def test_all_child_elements_present(self):
        root = seed_loader.build_xml([_make_exhibit()])
        ex = root.find("Exhibit")
        for element_name in seed_loader.FIELD_TO_ELEMENT.values():
            self.assertIsNotNone(ex.find(element_name), f"<{element_name}> missing")

    def test_field_values_match(self):
        exhibit = _make_exhibit(
            exhibit_number="X",
            title="My Title",
            bates_number="B-999",
            pages="77",
        )
        root = seed_loader.build_xml([exhibit])
        ex = root.find("Exhibit")
        self.assertEqual(ex.findtext("Title"), "My Title")
        self.assertEqual(ex.findtext("BatesNumber"), "B-999")
        self.assertEqual(ex.findtext("Pages"), "77")


# ---------------------------------------------------------------------------
# to_xml_string tests
# ---------------------------------------------------------------------------

class TestToXmlString(unittest.TestCase):
    def test_xml_declaration_present(self):
        root = seed_loader.build_xml([_make_exhibit()])
        xml_str = seed_loader.to_xml_string(root)
        self.assertTrue(xml_str.startswith("<?xml"))

    def test_output_is_valid_xml(self):
        root = seed_loader.build_xml([_make_exhibit()])
        xml_str = seed_loader.to_xml_string(root)
        parsed = ET.fromstring(xml_str.encode("utf-8"))
        self.assertEqual(parsed.tag, "ExhibitList")


# ---------------------------------------------------------------------------
# Round-trip test (load then emit)
# ---------------------------------------------------------------------------

class TestRoundTrip(unittest.TestCase):
    def test_load_then_emit_preserves_values(self):
        original = [
            _make_exhibit(exhibit_number="R1", title="Round-trip Title",
                          bates_number="RT-001", pages="99"),
        ]
        xml_in = _sample_xml(original)
        path = _write_temp(".xml", xml_in)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)

        root = seed_loader.build_xml(records, case_number="24-00001")
        xml_out = seed_loader.to_xml_string(root)
        parsed = ET.fromstring(xml_out.encode("utf-8"))

        ex = parsed.find("Exhibit")
        self.assertEqual(ex.findtext("ExhibitNumber"), "R1")
        self.assertEqual(ex.findtext("Title"), "Round-trip Title")
        self.assertEqual(ex.findtext("BatesNumber"), "RT-001")
        self.assertEqual(ex.findtext("Pages"), "99")
        self.assertEqual(parsed.get("caseNumber"), "24-00001")

    def test_round_trip_exhibit_count_preserved(self):
        originals = [_make_exhibit(exhibit_number=str(i)) for i in range(4)]
        xml_in = _sample_xml(originals)
        path = _write_temp(".xml", xml_in)
        try:
            records = seed_loader.load_seed_facts(path)
        finally:
            os.unlink(path)
        root = seed_loader.build_xml(records)
        self.assertEqual(len(root.findall("Exhibit")), 4)


# ---------------------------------------------------------------------------
# Integration test using the bundled seed_facts.xml
# ---------------------------------------------------------------------------

class TestIntegrationSeedFactsFile(unittest.TestCase):
    """End-to-end test using the seed_facts.xml file shipped with the repo."""

    SEED_FILE = os.path.join(os.path.dirname(__file__), "..", "seed_facts.xml")

    def test_seed_file_loads_three_exhibits(self):
        records = seed_loader.load_seed_facts(self.SEED_FILE)
        self.assertEqual(len(records), 3)

    def test_seed_file_all_fields_present(self):
        records = seed_loader.load_seed_facts(self.SEED_FILE)
        for record in records:
            for field in seed_loader.REQUIRED_FIELDS:
                self.assertIn(field, record)

    def test_seed_file_emits_valid_xml(self):
        records = seed_loader.load_seed_facts(self.SEED_FILE)
        root = seed_loader.build_xml(records, case_number="24-12345")
        xml_str = seed_loader.to_xml_string(root)
        parsed = ET.fromstring(xml_str.encode("utf-8"))
        self.assertEqual(parsed.tag, "ExhibitList")
        self.assertEqual(len(parsed.findall("Exhibit")), 3)

    def test_seed_file_exhibit_numbers(self):
        records = seed_loader.load_seed_facts(self.SEED_FILE)
        numbers = [r["exhibit_number"] for r in records]
        self.assertEqual(numbers, ["1", "2", "3"])


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCli(unittest.TestCase):
    SEED_FILE = os.path.join(os.path.dirname(__file__), "..", "seed_facts.xml")

    def test_seed_only_returns_zero(self):
        ret = seed_loader.main(["--seed", self.SEED_FILE])
        self.assertEqual(ret, 0)

    def test_seed_with_case_number_returns_zero(self):
        ret = seed_loader.main(["--seed", self.SEED_FILE, "--case-number", "24-99999"])
        self.assertEqual(ret, 0)

    def test_output_written_to_file(self):
        fd, out_path = tempfile.mkstemp(suffix=".xml")
        os.close(fd)
        try:
            ret = seed_loader.main([
                "--seed", self.SEED_FILE,
                "--output", out_path,
                "--case-number", "24-99999",
            ])
            self.assertEqual(ret, 0)
            with open(out_path, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("ExhibitList", content)
            self.assertIn("Ninth Circuit", content)
            self.assertIn("24-99999", content)
        finally:
            os.unlink(out_path)

    def test_missing_seed_arg_exits_nonzero(self):
        with self.assertRaises(SystemExit) as ctx:
            seed_loader.main([])
        self.assertNotEqual(ctx.exception.code, 0)

    def test_nonexistent_file_returns_error(self):
        ret = seed_loader.main(["--seed", "/nonexistent/path/file.xml"])
        self.assertEqual(ret, 1)

    def test_invalid_xml_returns_error(self):
        path = _write_temp(".xml", "<broken><xml>")
        try:
            ret = seed_loader.main(["--seed", path])
        finally:
            os.unlink(path)
        self.assertEqual(ret, 1)


if __name__ == "__main__":
    unittest.main()
