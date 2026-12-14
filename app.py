"""Kalvi Reading Room - Books API (Flask + sqlite3, no ORM)."""
import os
import re
import sqlite3
from contextlib import closing
from datetime import date
from functools import partial, wraps

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.routing import IntegerConverter

import loans

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("LIBRARY_DB", "library.db")
CATEGORIES = ("Tamil", "Fiction", "Biography", "Science")

app = Flask(__name__)
app.json.sort_keys = False
MAX_ID = 2**31 - 1  # larger numbers overflow sqlite3 and would become a 500
app.url_map.converters["int"] = partial(IntegerConverter, max=MAX_ID)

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


def is_date(value):
    """True only for a real date written exactly as YYYY-MM-DD."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        return date.fromisoformat(value).year < 9999  # due_date() adds 14 days
    except ValueError:
        return False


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


# AI-assisted (Claude), checked by me
@app.post("/loans")
@require_api_key
def borrow():
    body = json_body()
    if body is None:
        return error("Request body must be JSON", 400)
    borrowed_on = body.get("borrowed_on") or date.today().isoformat()
    details = {f: "Must be a whole number" for f in ("book_id", "member_id")
               if type(body.get(f)) is not int or not 0 < body[f] <= MAX_ID}
    if not is_date(borrowed_on):
        details["borrowed_on"] = "Must be a date as YYYY-MM-DD"
    if details:
        return invalid(details)
    with closing(get_db()) as con, con:
        con.execute("BEGIN IMMEDIATE")  # two requests must not lend the last copy
        if not con.execute("SELECT 1 FROM members WHERE id = ?", (body["member_id"],)).fetchone():
            return error("Member not found", 404)
        book = find_book(con, body["book_id"])
        if not book:
            return error("Book not found", 404)
        if book["available"] <= 0:
            return error("No copies available", 409)
        active = con.execute(
            "SELECT COUNT(*) FROM loans WHERE member_id = ? AND returned_on IS NULL",
            (body["member_id"],),
        ).fetchone()[0]
        if not loans.can_borrow(active):
            return error("Member already has 3 books on loan", 409)
        cur = con.execute(
            "INSERT INTO loans (book_id, member_id, borrowed_on, due_on) VALUES (?, ?, ?, ?)",
            (body["book_id"], body["member_id"], borrowed_on, loans.due_date(borrowed_on)),
        )
        loan = con.execute("SELECT * FROM loans WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(loan)), 201


# AI-assisted (Claude), checked by me
@app.post("/loans/<int:loan_id>/return")
@require_api_key
def return_loan(loan_id):
    body = json_body() if request.get_data() else {}  # returned_on is optional
    if body is None:
        return error("Request body must be JSON", 400)
    returned_on = body.get("returned_on") or date.today().isoformat()
    if not is_date(returned_on):
        return invalid({"returned_on": "Must be a date as YYYY-MM-DD"})
    with closing(get_db()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        loan = con.execute("SELECT * FROM loans WHERE id = ?", (loan_id,)).fetchone()
        if not loan:
            return error("Loan not found", 404)
        if loan["returned_on"]:
            return error("Loan already returned", 409)
        con.execute(
            "UPDATE loans SET returned_on = ?, fine = ? WHERE id = ?",
            (returned_on, loans.calculate_fine(loan["due_on"], returned_on), loan_id),
        )
        loan = con.execute("SELECT * FROM loans WHERE id = ?", (loan_id,)).fetchone()
    return jsonify(dict(loan))


# AI-assisted (Claude), checked by me
@app.get("/members/<int:member_id>/summary")
def summary(member_id):
    today = request.args.get("today") or date.today().isoformat()
    if not is_date(today):
        return invalid({"today": "Must be a date as YYYY-MM-DD"})
    with closing(get_db()) as con:
        member = con.execute("SELECT name FROM members WHERE id = ?", (member_id,)).fetchone()
        if not member:
            return error("Member not found", 404)
        rows = [dict(r) for r in con.execute(
            "SELECT due_on, returned_on, fine FROM loans WHERE member_id = ?", (member_id,))]
    return jsonify(member_id=member_id, name=member["name"], **loans.member_summary(rows, today))


if not os.path.exists(DB_PATH):
    init_db()

if __name__ == "__main__":
    app.run(debug=False)
