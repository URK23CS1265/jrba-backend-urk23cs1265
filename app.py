"""Kalvi Reading Room - Books API (Flask + sqlite3, no ORM)."""
import os
import sqlite3
from contextlib import closing
from functools import wraps

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("LIBRARY_DB", "library.db")
CATEGORIES = ("Tamil", "Fiction", "Biography", "Science")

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


def invalid(details):
    return jsonify(error="Validation failed", details=details), 400


# AI-assisted (Claude), checked by me
def require_api_key(view):
    """401 unless the X-API-Key header matches; checked before the body is read."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        expected = os.environ.get("LIBRARY_API_KEY", "kalvi-dev-key")
        if request.headers.get("X-API-Key") != expected:
            return error("Invalid or missing API key", 401)
        return view(*args, **kwargs)
    return wrapper


def json_body():
    """The request body as a dict, or None if it is not a JSON object."""
    body = request.get_json(force=True, silent=True)
    return body if isinstance(body, dict) else None


# AI-assisted (Claude), checked by me
def validate_book(body):
    """Return (clean_values, details); details has one entry per wrong field."""
    clean, details = {}, {}
    for field in ("title", "author"):
        value = body.get(field)
        if not isinstance(value, str) or not value.strip():
            details[field] = "Required text"
        elif len(value.strip()) > 200:
            details[field] = "At most 200 characters"
        else:
            clean[field] = value.strip()
    if body.get("category") in CATEGORIES:
        clean["category"] = body["category"]
    else:
        details["category"] = "Must be one of " + ", ".join(CATEGORIES)
    copies = body.get("copies")
    # type() instead of isinstance(): True is an int in Python but is not a number here
    if type(copies) is int and 0 <= copies <= 50:
        clean["copies"] = copies
    else:
        details["copies"] = "Must be a whole number from 0 to 50"
    return clean, details


@app.errorhandler(404)
def not_found(_):
    return error("Not found", 404)


@app.errorhandler(405)
def method_not_allowed(_):
    return error("Method not allowed", 405)


@app.errorhandler(Exception)
def crash(exc):
    if isinstance(exc, HTTPException):
        return error(exc.name, exc.code)
    app.logger.exception("Unhandled error")
    return error("Internal server error", 500)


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


# AI-assisted (Claude), checked by me
@app.post("/books")
@require_api_key
def create_book():
    body = json_body()
    if body is None:
        return error("Request body must be JSON", 400)
    book, details = validate_book(body)
    if details:
        return invalid(details)
    with closing(get_db()) as con, con:
        cur = con.execute(
            "INSERT INTO books (title, author, category, copies) VALUES (?, ?, ?, ?)",
            (book["title"], book["author"], book["category"], book["copies"]),
        )
        created = find_book(con, cur.lastrowid)
    return jsonify(created), 201


# AI-assisted (Claude), checked by me
@app.put("/books/<int:book_id>")
@require_api_key
def replace_book(book_id):
    with closing(get_db()) as con, con:
        if not find_book(con, book_id):
            return error("Book not found", 404)
        body = json_body()
        if body is None:
            return error("Request body must be JSON", 400)
        book, details = validate_book(body)
        if details:
            return invalid(details)
        con.execute(
            "UPDATE books SET title = ?, author = ?, category = ?, copies = ? WHERE id = ?",
            (book["title"], book["author"], book["category"], book["copies"], book_id),
        )
        updated = find_book(con, book_id)
    return jsonify(updated)


# AI-assisted (Claude), checked by me
@app.delete("/books/<int:book_id>")
@require_api_key
def delete_book(book_id):
    with closing(get_db()) as con, con:
        if not find_book(con, book_id):
            return error("Book not found", 404)
        if con.execute("SELECT 1 FROM loans WHERE book_id = ?", (book_id,)).fetchone():
            return error("Book cannot be deleted because it has loans", 409)
        con.execute("DELETE FROM books WHERE id = ?", (book_id,))
    return "", 204


if not os.path.exists(DB_PATH):
    init_db()

if __name__ == "__main__":
    app.run(debug=False)
