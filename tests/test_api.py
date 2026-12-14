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
