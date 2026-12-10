import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND.parent / "data"
sys.path.insert(0, str(BACKEND))


@pytest.fixture(scope="session")
def frames():
    from forecasting.ingest import clean_company_bookings, clean_sltda, read_table
    b = read_table((DATA / "company_bookings.xlsx").read_bytes(), "company_bookings.xlsx")
    bookings, _ = clean_company_bookings(next(iter(b.values())))
    sltda, _ = clean_sltda(read_table((DATA / "sltda_arrivals.xlsx").read_bytes(), "sltda_arrivals.xlsx"))
    return bookings, sltda


@pytest.fixture(scope="session")
def monthly(frames):
    from forecasting.monthly import build_monthly
    return build_monthly(*frames)
