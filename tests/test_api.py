import os
import pytest

os.environ["LIBRARY_DB"] = "test_library.db"   # tests use their own database
import app as library_app
import loans

KEY = {"X-API-Key": "kalvi-dev-key"}


@pytest.fixture
def client():
    library_app.init_db()                      # fresh tables + seed data for every test
    return library_app.app.test_client()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_due_date_is_14_days_later():
    assert loans.due_date("2026-12-06") == "2026-12-20"


# ---- my own tests below ----
# AI-assisted (Claude), checked by me: all tests below
def test_due_date_crosses_a_month():
    assert loans.due_date("2026-11-25") == "2026-12-09"


def test_fine_for_a_late_book():
    assert loans.calculate_fine("2026-11-03", "2026-11-08") == 10
    assert loans.calculate_fine("2026-11-15", "2026-11-14") == 0
    assert loans.calculate_fine("2026-11-15", "2026-11-15") == 0


def test_fine_never_more_than_100():
    assert loans.calculate_fine("2026-10-01", "2026-11-25") == 100


def test_can_borrow_at_most_3_books():
    assert loans.can_borrow(2) is True
    assert loans.can_borrow(3) is False


def test_is_overdue_only_after_the_due_date():
    assert loans.is_overdue("2026-11-24", None, "2026-12-06") is True
    assert loans.is_overdue("2026-12-06", None, "2026-12-06") is False
    assert loans.is_overdue("2026-11-24", "2026-11-20", "2026-12-06") is False


def test_member_summary_totals():
    rows = [{"due_on": "2026-11-24", "returned_on": None, "fine": 0},
            {"due_on": "2026-11-03", "returned_on": "2026-11-08", "fine": 10}]
    assert loans.member_summary(rows, "2026-12-06") == {
        "active_loans": 1, "overdue_loans": 1, "total_fine": 10}


def test_get_books_count_and_filters(client):
    assert client.get("/books").get_json()["count"] == 10
    assert client.get("/books?category=science&search=THE").get_json()["count"] == 1
    assert client.get("/books?search=' OR '1'='1").get_json()["count"] == 0


def test_missing_book_and_unknown_url_are_json(client):
    assert client.get("/books/99").get_json() == {"error": "Book not found"}
    assert client.get("/nothing").get_json() == {"error": "Not found"}
    assert client.delete("/books").status_code == 405


def test_write_needs_api_key(client):
    response = client.post("/books", json={})
    assert response.status_code == 401
    assert response.get_json() == {"error": "Invalid or missing API key"}


def test_book_validation_lists_every_field(client):
    bad = {"title": "", "author": "Kalki", "category": "Comics", "copies": -2}
    response = client.post("/books", headers=KEY, json=bad)
    assert response.status_code == 400
    assert set(response.get_json()["details"]) == {"title", "category", "copies"}
    response = client.post("/books", headers=KEY, data="hello")
    assert response.get_json() == {"error": "Request body must be JSON"}


def test_create_replace_delete_book(client):
    book = {"title": "Kurinji Malar", "author": "Na. Parthasarathy", "category": "Tamil", "copies": 2}
    created = client.post("/books", headers=KEY, json=book)
    assert created.status_code == 201
    assert (created.get_json()["id"], created.get_json()["available"]) == (11, 2)
    assert client.put("/books/11", headers=KEY, json={**book, "copies": 4}).get_json()["available"] == 4
    assert client.delete("/books/11", headers=KEY).status_code == 204
    assert client.get("/books/11").status_code == 404
    assert client.delete("/books/1", headers=KEY).status_code == 409


def test_borrow_and_return_with_fine(client):
    def borrow(book_id, member_id):
        body = {"book_id": book_id, "member_id": member_id, "borrowed_on": "2026-12-06"}
        return client.post("/loans", headers=KEY, json=body)

    assert borrow(7, 4).get_json() == {"error": "No copies available"}
    loan = borrow(6, 4)
    assert loan.status_code == 201
    assert (loan.get_json()["id"], loan.get_json()["due_on"], loan.get_json()["fine"]) == (9, "2026-12-20", 0)
    returned = client.post("/loans/5/return", headers=KEY, json={"returned_on": "2026-12-06"})
    assert returned.get_json()["fine"] == 34
    again = client.post("/loans/5/return", headers=KEY, json={"returned_on": "2026-12-06"})
    assert again.status_code == 409


def test_member_limit_and_summary(client):
    for book_id, status in ((3, 201), (5, 201), (9, 409)):
        body = {"book_id": book_id, "member_id": 1, "borrowed_on": "2026-12-06"}
        assert client.post("/loans", headers=KEY, json=body).status_code == status
    data = client.get("/members/2/summary?today=2026-12-06").get_json()
    assert (data["active_loans"], data["overdue_loans"], data["total_fine"]) == (1, 1, 10)
    assert client.get("/members/99/summary").status_code == 404


def test_oversized_numbers_and_dates_are_not_crashes(client):
    assert client.get("/books/99999999999999999999").status_code == 404
    body = {"book_id": 10**30, "member_id": 4}
    assert client.post("/loans", headers=KEY, json=body).status_code == 400
    body = {"book_id": 6, "member_id": 4, "borrowed_on": "9999-12-31"}
    assert client.post("/loans", headers=KEY, json=body).status_code == 400
