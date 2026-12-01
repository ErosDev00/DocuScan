# DocuScan (English summary)

DocuScan is a web application that **extracts text from scanned documents (PDF or images) with OCR and makes it
searchable**. Users upload documents, follow processing, read the extracted text page by page and search across
everything with highlighted snippets and a direct link to the matching page. The interface is available in
**English and French** (instant switch, remembered choice).

Stack: React + TypeScript, FastAPI, PostgreSQL full-text search, Redis + RQ worker, PyMuPDF, Tesseract.

## Quick start

```bash
cp .env.example .env        # set POSTGRES_PASSWORD and SECRET_KEY
docker compose up --build -d
docker compose exec api python -m app.cli seed-demo   # optional demo data
```

Open <http://localhost:8080>. Demo account: `demo@docuscan.local` / `Demo-Passw0rd!`.
Admin account: `ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env`.

The full documentation is written in French: see [README.md](README.md), [docs/](docs/) and the user guide
(`GUIDE_UTILISATION.docx`). Error messages returned by the API follow the `Accept-Language` header (FR/EN).
