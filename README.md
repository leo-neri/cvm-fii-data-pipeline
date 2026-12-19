# CVM Real Estate Funds Data Pipeline

A scheduled Python job that downloads monthly data on Brazilian real estate investment funds (FIIs) from the CVM open-data portal, cleans it and pushes it to a REST API.

[Leia em português](README.pt-BR.md)

## Flow

1. `GET /api/fii-cnpjs/` asks the main API which funds it tracks.
2. Downloads the yearly ZIP from CVM and extracts the monthly CSV.
3. Normalizes fund IDs (CNPJ) and keeps only tracked funds.
4. `POST /api/fii-data/` sends the records, signed with HMAC.

The year is detected automatically, and the job runs weekly as a cron service.

## Stack

Python (standard library csv, zipfile and asyncio), requests, HMAC request signing, cron on Render.

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env.local   # point MAIN_SERVER_URL at your API
python main.py
```

The `test_*.py` scripts cover HMAC signing, the API contract and an end-to-end run.
