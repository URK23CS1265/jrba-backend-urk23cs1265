# Kalvi Reading Room – Back-end API

A REST API for a small community library in Madurai: books, loans, fines and member summaries.
Flask + Python's built-in `sqlite3` (no ORM) with pytest.

## How to run

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   or   source .venv/bin/activate   (Mac/Linux)
pip install -r requirements.txt
python app.py                   # http://127.0.0.1:5000  (creates library.db on first start)
python -m pytest                # tests use their own test_library.db
```

Settings: `LIBRARY_DB` (default `library.db`), `LIBRARY_API_KEY` (default `kalvi-dev-key`).
Every `POST`, `PUT` and `DELETE` needs the header `X-API-Key`.

## Endpoints

| Method | Path | What it does | Success |
|--------|------|--------------|---------|
| GET | `/health` | Health check | 200 |
| GET | `/books` | List books; optional `category` and `search` | 200 |
| GET | `/books/<id>` | One book with `available` copies | 200 |
| POST | `/books` | Add a book | 201 |
| PUT | `/books/<id>` | Replace a book | 200 |
| DELETE | `/books/<id>` | Delete a book that has no loans | 204 |
| POST | `/loans` | Borrow a book (14 days, at most 3 per member) | 201 |
| POST | `/loans/<id>/return` | Return a book and calculate the fine (Rs 2 a day, max Rs 100) | 200 |
| GET | `/members/<id>/summary?today=YYYY-MM-DD` | Active and overdue loans and total fine | 200 |

Errors are always JSON: 400 (validation), 401 (API key), 404, 405, 409 and 500.
