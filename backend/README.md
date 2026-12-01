# AI HomeConnect – backend

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py              # writes data/listings.json (SAMPLE data, 232 listings, 7 cities)
.venv/bin/pytest -q                   # scoring tests
.venv/bin/uvicorn app:app --reload    # API docs at http://127.0.0.1:8000/docs
```

- `scoring.py` – filter, 10 sub-scores, weighted score, taste boost (+6 max), strengths/trade-offs
- `seed.py` – synthetic listings + workplace hubs per city
- `app.py` – `GET /meta`, `GET /listings`, `POST /recommend`
