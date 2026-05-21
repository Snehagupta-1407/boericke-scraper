# Boericke's Homoeopathic Materia Medica Scraper

A Python web scraper that extracts remedy data from Boericke's Homoeopathic Materia Medica and converts it into a structured JSON dataset.

Source: http://homeoint.org/books/boericmm/

## Features

- Scrapes all remedy index pages (A–Z)
- Extracts:
  - Abbreviation
  - Full remedy name
  - Common name
  - General description
  - Organ-system sections
  - Relationships
- Cleans HTML and whitespace
- Handles HTTP failures gracefully
- Stores failed URLs in `failed_urls.txt`
- Resumable scraping:
  - skips already-scraped URLs
  - continues from previous runs
- Incremental JSON saving
- Progress logging in terminal

---

## Project Structure

```text
boericke-scraper/
├── scraper.py
├── requirements.txt
├── README.md
├── boericke_remedies.json
├── sample_output.json
└── failed_urls.txt
```

## Requirements

- Python 3.9+
- requests
- beautifulsoup4

Install dependencies:

```bash
pip install -r requirements.txt
```

Or:

```bash
pip install requests==2.31.0 beautifulsoup4==4.12.3
```

---

## Setup

Clone repository:

```bash
git clone <your-repo-link>
cd boericke-scraper
```

Create virtual environment:

Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

Linux / Mac:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install packages:

```bash
pip install -r requirements.txt
```

---

## Run Scraper

Run:

```bash
python scraper.py
```

Progress output example:

```text
── Letter A ──

[A] Scraped 1/87 - ABIES CANADENSIS
[A] Scraped 2/87 - ABIES NIGRA
```

---

## Test Mode

To test on a single letter before running A–Z:

In `scraper.py`:

```python
TEST_MODE=True
letters="A" if TEST_MODE else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
```

For full scraping:

```python
TEST_MODE=False
```

---

## Resume Support

Scraping automatically resumes.

If `boericke_remedies.json` already exists:

- existing URLs are loaded
- already-scraped remedies are skipped
- scraper continues from remaining entries

Example:

```text
[A] SKIP ABIES-C (already scraped)
```

---

## Output Schema

Each remedy follows:

```json
{
  "abbreviation":"ABIES-C",
  "full_name":"ABIES CANADENSIS-PINUS CANADENSIS",
  "common_name":"Hemlock Spruce",
  "source_url":"http://homeoint.org/books/boericmm/a/abies-c.htm",
  "letter":"A",
  "general":"General remedy description...",
  "sections":{
      "Head":"...",
      "Stomach":"...",
      "Dose":"..."
  },
  "relationships":"Compare: ..."
}
```

---

## Error Handling

Failed requests are logged automatically:

```text
failed_urls.txt
```

Scraping continues even if some URLs fail.

---

## Notes

- Delay added between requests to avoid overloading server
- HTML tags removed before saving
- Multiple spaces/newlines cleaned
- Supports incremental saving to prevent data loss