# Boericke Scraper

Scrapes [Boericke's Homoeopathic Materia Medica](http://homeoint.org/books/boericmm/index.htm) → `boericke_remedies.json`.

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python scraper.py
```

## Resume

Just re-run. Already-scraped URLs (matched by `source_url`) are skipped automatically.

## Output

| File | Description |
|---|---|
| `boericke_remedies.json` | Full A–Z dataset |
| `failed_urls.txt` | URLs that errored (retry manually if needed) |

## Progress format

```
[A] Scraped 12/87 - ACONITUM NAPELLUS
```
