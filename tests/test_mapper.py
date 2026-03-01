"""Tests for mapper.py"""

import json
import os
import sys
import tempfile
import textwrap
import unittest
from xml.etree import ElementTree as ET

# Ensure the repo root is on the path so mapper can be imported directly.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import mapper


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_temp(suffix: str, content: str) -> str:
    """Write *content* to a temp file with the given suffix and return its path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


# ---------------------------------------------------------------------------
# Reader tests
# ---------------------------------------------------------------------------

class TestReadCsv(unittest.TestCase):
    def test_reads_all_rows(self):
        content = textwrap.dedent("""\
            exhibit_number,title,date,description,doc_type,bates_number,pages
            1,Report,2023-01-01,A report,Report,B-001,10
            2,Letter,2023-02-01,A letter,Correspondence,B-011,2
        """)
        path = _write_temp(".csv", content)
        try:
            records = mapper.read_csv(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["exhibit_number"], "1")
        self.assertEqual(records[1]["title"], "Letter")

    def test_strips_whitespace(self):
        content = "exhibit_number , title , date , description , doc_type , bates_number , pages\n 3 , Doc , 2023-03-01 , Desc , Type , B-020 , 5\n"
        path = _write_temp(".csv", content)
        try:
            records = mapper.read_csv(path)
        finally:
            os.unlink(path)
        self.assertEqual(records[0]["exhibit_number"], "3")
        self.assertEqual(records[0]["title"], "Doc")


class TestReadJson(unittest.TestCase):
    def test_reads_array(self):
        data = [
            {"exhibit_number": "A", "title": "T1", "date": "2023-01-01",
             "description": "D1", "doc_type": "Report", "bates_number": "B-001", "pages": "5"},
        ]
        path = _write_temp(".json", json.dumps(data))
        try:
            records = mapper.read_json(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["exhibit_number"], "A")

    def test_reads_single_object(self):
        data = {"exhibit_number": "B", "title": "T2", "date": "2023-02-01",
                "description": "D2", "doc_type": "Letter", "bates_number": "B-006", "pages": "1"}
        path = _write_temp(".json", json.dumps(data))
        try:
            records = mapper.read_json(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["title"], "T2")


class TestReadTxt(unittest.TestCase):
    def test_reads_pipe_delimited(self):
        content = textwrap.dedent("""\
            exhibit_number|title|date|description|doc_type|bates_number|pages
            I|Email|2022-08-10|An email|Correspondence|B-100|3
            II|Photo|2022-08-11|A photo|Photograph|B-103|1
        """)
        path = _write_temp(".txt", content)
        try:
            records = mapper.read_txt(path)
        finally:
            os.unlink(path)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["exhibit_number"], "I")
        self.assertEqual(records[1]["doc_type"], "Photograph")


# ---------------------------------------------------------------------------
# Normalisation tests
# ---------------------------------------------------------------------------

class TestNormalize(unittest.TestCase):
    def _make_record(self, **kwargs):
        base = {
            "exhibit_number": "1", "title": "T", "date": "2023-01-01",
            "description": "D", "doc_type": "Report", "bates_number": "B-001", "pages": "1",
        }
        base.update(kwargs)
        return base

    def test_valid_record_passes(self):
        records = [self._make_record()]
        result = mapper.normalize(records)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["exhibit_number"], "1")

    def test_only_required_fields_in_output(self):
        record = self._make_record()
        record["extra_field"] = "should be dropped"
        result = mapper.normalize([record])
        self.assertNotIn("extra_field", result[0])

    def test_missing_field_raises(self):
        record = self._make_record()
        del record["title"]
        with self.assertRaises(ValueError) as ctx:
            mapper.normalize([record])
        self.assertIn("title", str(ctx.exception))


# ---------------------------------------------------------------------------
# XML output tests
# ---------------------------------------------------------------------------

class TestBuildXml(unittest.TestCase):
    def _sample_exhibit(self, num="1"):
        return {
            "exhibit_number": num,
            "title": f"Exhibit {num} Title",
            "date": "2023-01-01",
            "description": f"Description for exhibit {num}",
            "doc_type": "Report",
            "bates_number": f"B-{num.zfill(3)}",
            "pages": "10",
        }

    def test_root_element_name(self):
        root = mapper.build_xml([self._sample_exhibit()])
        self.assertEqual(root.tag, "ExhibitList")

    def test_court_attribute(self):
        root = mapper.build_xml([self._sample_exhibit()])
        self.assertIn("Ninth Circuit", root.get("court"))

    def test_case_number_attribute(self):
        root = mapper.build_xml([self._sample_exhibit()], case_number="23-12345")
        self.assertEqual(root.get("caseNumber"), "23-12345")

    def test_no_case_number_omits_attribute(self):
        root = mapper.build_xml([self._sample_exhibit()])
        self.assertNotIn("caseNumber", root.attrib)

    def test_exhibit_count(self):
        exhibits = [self._sample_exhibit(str(i)) for i in range(1, 4)]
        root = mapper.build_xml(exhibits)
        self.assertEqual(len(root.findall("Exhibit")), 3)

    def test_exhibit_id_attribute(self):
        root = mapper.build_xml([self._sample_exhibit("A")])
        ex = root.find("Exhibit")
        self.assertEqual(ex.get("id"), "A")

    def test_all_child_elements_present(self):
        root = mapper.build_xml([self._sample_exhibit()])
        ex = root.find("Exhibit")
        for tag in ("ExhibitNumber", "Title", "Date", "Description", "DocType", "BatesNumber", "Pages"):
            self.assertIsNotNone(ex.find(tag), f"<{tag}> missing")

    def test_field_values_match(self):
        exhibit = self._sample_exhibit("2")
        root = mapper.build_xml([exhibit])
        ex = root.find("Exhibit")
        self.assertEqual(ex.findtext("Title"), "Exhibit 2 Title")
        self.assertEqual(ex.findtext("BatesNumber"), "B-002")
        self.assertEqual(ex.findtext("Pages"), "10")


class TestToXmlString(unittest.TestCase):
    def test_xml_declaration_present(self):
        root = mapper.build_xml([{
            "exhibit_number": "1", "title": "T", "date": "2023-01-01",
            "description": "D", "doc_type": "R", "bates_number": "B-001", "pages": "1",
        }])
        xml_str = mapper.to_xml_string(root)
        self.assertTrue(xml_str.startswith("<?xml"))

    def test_output_is_valid_xml(self):
        root = mapper.build_xml([{
            "exhibit_number": "1", "title": "T", "date": "2023-01-01",
            "description": "D", "doc_type": "R", "bates_number": "B-001", "pages": "1",
        }])
        xml_str = mapper.to_xml_string(root)
        # Should not raise
        parsed = ET.fromstring(xml_str.encode("utf-8"))
        self.assertEqual(parsed.tag, "ExhibitList")


# ---------------------------------------------------------------------------
# Integration test using sample files
# ---------------------------------------------------------------------------

class TestIntegrationSampleFiles(unittest.TestCase):
    """End-to-end test using the sample files shipped with the repository."""

    SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

    def _sample(self, filename: str) -> str:
        return os.path.join(self.SAMPLES_DIR, filename)

    def test_all_three_formats_produce_nine_exhibits(self):
        records = (
            mapper.read_csv(self._sample("exhibits.csv"))
            + mapper.read_json(self._sample("exhibits.json"))
            + mapper.read_txt(self._sample("exhibits.txt"))
        )
        exhibits = mapper.normalize(records)
        root = mapper.build_xml(exhibits, case_number="24-99999")
        self.assertEqual(len(root.findall("Exhibit")), 9)

    def test_xml_is_well_formed(self):
        records = (
            mapper.read_csv(self._sample("exhibits.csv"))
            + mapper.read_json(self._sample("exhibits.json"))
            + mapper.read_txt(self._sample("exhibits.txt"))
        )
        exhibits = mapper.normalize(records)
        root = mapper.build_xml(exhibits)
        xml_str = mapper.to_xml_string(root)
        parsed = ET.fromstring(xml_str.encode("utf-8"))
        self.assertEqual(parsed.tag, "ExhibitList")

    def test_csv_exhibit_numbers(self):
        records = mapper.normalize(mapper.read_csv(self._sample("exhibits.csv")))
        numbers = [r["exhibit_number"] for r in records]
        self.assertEqual(numbers, ["1", "2", "3"])

    def test_json_exhibit_numbers(self):
        records = mapper.normalize(mapper.read_json(self._sample("exhibits.json")))
        numbers = [r["exhibit_number"] for r in records]
        self.assertEqual(numbers, ["A", "B", "C"])

    def test_txt_exhibit_numbers(self):
        records = mapper.normalize(mapper.read_txt(self._sample("exhibits.txt")))
        numbers = [r["exhibit_number"] for r in records]
        self.assertEqual(numbers, ["I", "II", "III"])


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCli(unittest.TestCase):
    SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

    def _sample(self, filename: str) -> str:
        return os.path.join(self.SAMPLES_DIR, filename)

    def test_no_args_returns_error(self):
        ret = mapper.main([])
        self.assertEqual(ret, 1)

    def test_csv_only_returns_zero(self):
        ret = mapper.main(["--csv", self._sample("exhibits.csv")])
        self.assertEqual(ret, 0)

    def test_json_only_returns_zero(self):
        ret = mapper.main(["--json", self._sample("exhibits.json")])
        self.assertEqual(ret, 0)

    def test_txt_only_returns_zero(self):
        ret = mapper.main(["--txt", self._sample("exhibits.txt")])
        self.assertEqual(ret, 0)

    def test_all_three_sources_returns_zero(self):
        ret = mapper.main([
            "--csv", self._sample("exhibits.csv"),
            "--json", self._sample("exhibits.json"),
            "--txt", self._sample("exhibits.txt"),
            "--case-number", "24-99999",
        ])
        self.assertEqual(ret, 0)

    def test_output_written_to_file(self):
        fd, out_path = tempfile.mkstemp(suffix=".xml")
        os.close(fd)
        try:
            ret = mapper.main([
                "--csv", self._sample("exhibits.csv"),
                "--output", out_path,
            ])
            self.assertEqual(ret, 0)
            with open(out_path, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("ExhibitList", content)
            self.assertIn("Ninth Circuit", content)
        finally:
            os.unlink(out_path)


if __name__ == "__main__":
    unittest.main()
