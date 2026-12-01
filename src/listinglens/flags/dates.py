from __future__ import annotations

from calendar import monthrange
from datetime import date

# Calendar arithmetic for the window and the deadlines (D82): whole years and whole months, the
# day clamped to the month's last day, so 29 February steps back to the 28th.


def _on(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, monthrange(year, month)[1]))


def years_before(day: date, years: int) -> date:
    return _on(day.year - years, day.month, day.day)


def years_after(day: date, years: int) -> date:
    return _on(day.year + years, day.month, day.day)


def months_after(day: date, months: int) -> date:
    index = day.month - 1 + months
    return _on(day.year + index // 12, index % 12 + 1, day.day)
