"""Kalvi Reading Room - Books API (Flask + sqlite3, no ORM)."""
import os
import sqlite3
from contextlib import closing

from flask import Flask, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("LIBRARY_DB", "library.db")

app = Flask(__name__)
app.json.sort_keys = False

# every book carries "available" = copies minus loans not yet returned (query Q5)
# AI-assisted (Claude), checked by me
BOOK_SELECT = """
SELECT b.id, b.title, b.author, b.category, b.copies,
       b.copies - COUNT(l.id) AS available
FROM books b
LEFT JOIN loans l ON l.book_id = b.id AND l.returned_on IS NULL
"""


def get_db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


# AI-assisted (Claude), checked by me
def init_db():
    with closing(get_db()) as con:
        for name in ("schema.sql", "seed.sql"):
            with open(os.path.join(BASE_DIR, name), encoding="utf-8") as f:
                con.executescript(f.read())
        con.commit()


def find_book(con, book_id):
    row = con.execute(BOOK_SELECT + "WHERE b.id = ? GROUP BY b.id", (book_id,)).fetchone()
    return dict(row) if row else None


def error(message, status):
    return jsonify(error=message), status


@app.get("/health")
def health():
    return jsonify(status="ok")


# AI-assisted (Claude), checked by me
@app.get("/books")
def list_books():
    category = request.args.get("category") or None
    search = request.args.get("search") or None
    with closing(get_db()) as con:
        rows = con.execute(
            BOOK_SELECT
            + "WHERE (? IS NULL OR lower(b.category) = lower(?)) "
              "AND (? IS NULL OR instr(lower(b.title), lower(?)) > 0) "
              "GROUP BY b.id ORDER BY b.id",
            (category, category, search, search),
        ).fetchall()
    books = [dict(r) for r in rows]
    return jsonify(count=len(books), books=books)


@app.get("/books/<int:book_id>")
def get_book(book_id):
    with closing(get_db()) as con:
        book = find_book(con, book_id)
    return jsonify(book) if book else error("Book not found", 404)


if not os.path.exists(DB_PATH):
    init_db()

if __name__ == "__main__":
    app.run(debug=False)
