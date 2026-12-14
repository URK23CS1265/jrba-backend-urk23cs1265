# Bugs fixed in `loans.py`

Each fix is its own `Fix:` commit, together with the test that failed before it.

| # | Function | What goes wrong | Cause in the code | Fix | How I found it |
|---|----------|-----------------|-------------------|-----|----------------|
| 1 | `due_date` | A book borrowed on 2026-12-06 is due on 2026-12-19 instead of 2026-12-20 | Added `LOAN_DAYS - 1` days | Add `LOAN_DAYS` days | AI (Claude) pointed it out; `test_due_date_is_14_days_later` failed before the fix |
| 2 | `days_late` | Late books get no fine; early returns are charged | Subtracted `due - returned`, so late days were negative and clamped to 0 | `(returned - due).days` | AI pointed it out; `test_fine_for_a_late_book` failed before the fix |
| 3 | `calculate_fine` | A 55-days-late book is fined 110, above the Rs 100 limit | Compared the number of days with `MAX_FINE` instead of the fine | `if fine > MAX_FINE` | AI pointed it out; `test_fine_never_more_than_100` failed before the fix |
| 4 | `can_borrow` | A member with 3 books can borrow a 4th | Used `<=` | Use `<` | AI pointed it out; `test_can_borrow_at_most_3_books` failed before the fix |
| 5 | `is_overdue` | Raises `TypeError` for any book not yet returned | Compared a `date` with a text value | Convert `due_on` with `date.fromisoformat()` | AI pointed it out; `test_is_overdue_only_after_the_due_date` failed with the traceback |
| 6 | `member_summary` | Raises `KeyError: 'fines'` | Read a key that does not exist | Read `loan["fine"]` | AI pointed it out; `test_member_summary_totals` failed with the traceback |
