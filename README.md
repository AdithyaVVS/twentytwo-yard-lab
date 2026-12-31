# The 22 Yard Lab: IPL statistics

Ball-by-ball data from [Cricsheet](https://cricsheet.org) (Open Data Commons Attribution License).

## Setup (Windows PowerShell, with Docker Desktop running)

    py -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    docker compose up -d --wait
    .\.venv\Scripts\python -m pipeline.load "C:\Users\Adithya\Downloads\ipl_analysis\ipl_json.zip"
    .\.venv\Scripts\python -m pytest
    .\.venv\Scripts\python -m pipeline.validate

Stop the database with `docker compose stop`.

## API

    .\.venv\Scripts\python -m uvicorn api.main:app --reload

Open http://127.0.0.1:8000/docs to try `POST /stats/query` and `GET /meta`.

`python -m query.crosscheck` compares the engine with earlier independent research.
