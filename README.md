# Arch_Angels

A Python utility that reads exhibit data from **three source formats** (CSV, JSON, and pipe-delimited TXT) and maps them into a single unified XML output of exhibit blocks suitable for filing in the **United States Court of Appeals for the Ninth Circuit**.

---

## Features

- Reads exhibit records from CSV, JSON, and pipe-delimited TXT files
- Merges records from all three sources in order (CSV → JSON → TXT)
- Validates that every record contains all required fields
- Emits a well-formed, pretty-printed XML document conforming to the `ExhibitList` schema
- Supports an optional Ninth Circuit case number embedded in the XML root element
- Can write output to a file or to stdout

---

## Required Fields

Each source record must provide the following fields:

| Field            | Description                                      |
|------------------|--------------------------------------------------|
| `exhibit_number` | Exhibit identifier (e.g. `1`, `A`, `I`)          |
| `title`          | Document title                                   |
| `date`           | Document date (ISO-8601 preferred: `YYYY-MM-DD`) |
| `description`    | Brief description of the exhibit                 |
| `doc_type`       | Document type (e.g. `Transcript`, `Expert Report`) |
| `bates_number`   | Bates-stamp number or range                      |
| `pages`          | Page count or page range                         |

---

## Installation

No third-party dependencies are required — only the Python standard library.

```bash
python --version   # Python 3.12+ recommended
```

---

## Usage

```bash
python mapper.py [--csv FILE] [--json FILE] [--txt FILE]
                 [--output FILE] [--case-number NUMBER]
```

### Options

| Option            | Description                                             |
|-------------------|---------------------------------------------------------|
| `--csv FILE`      | Path to a CSV source file                               |
| `--json FILE`     | Path to a JSON source file                              |
| `--txt FILE`      | Path to a pipe-delimited TXT source file                |
| `--output FILE`   | Output file path (default: stdout)                      |
| `--case-number N` | Ninth Circuit case number to embed in the XML (optional)|

At least one of `--csv`, `--json`, or `--txt` must be supplied.

### Example — merge all three sample sources

```bash
python mapper.py \
  --csv  samples/exhibits.csv  \
  --json samples/exhibits.json \
  --txt  samples/exhibits.txt  \
  --case-number 24-12345       \
  --output exhibits_out.xml
```

### Example output

```xml
<?xml version="1.0" ?>
<ExhibitList court="United States Court of Appeals for the Ninth Circuit" caseNumber="24-12345">
  <Exhibit id="1">
    <ExhibitNumber>1</ExhibitNumber>
    <Title>Trial Transcript</Title>
    <Date>2023-01-15</Date>
    <Description>Official transcript of trial proceedings before the Honorable District Court</Description>
    <DocType>Transcript</DocType>
    <BatesNumber>BATES-001</BatesNumber>
    <Pages>125</Pages>
  </Exhibit>
  <!-- … additional exhibits … -->
</ExhibitList>
```

---

## Sample Files

Three sample input files are provided in the `samples/` directory:

| File                    | Format                | Exhibits |
|-------------------------|-----------------------|----------|
| `samples/exhibits.csv`  | CSV                   | 3        |
| `samples/exhibits.json` | JSON array            | 3        |
| `samples/exhibits.txt`  | Pipe-delimited TXT    | 3        |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

All 29 unit and integration tests should pass.
