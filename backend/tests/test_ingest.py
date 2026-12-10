import pandas as pd

from forecasting.ingest import clean_company_bookings
from forecasting.monthly import build_monthly, build_country_monthly, country_labels


def test_pii_dropped_but_month_name_kept():
    raw = pd.DataFrame({
        "Booking ID": [1, 2, 3], "Customer Name": ["A", "B", "C"], "Email": ["a@x", "b@x", "c@x"],
        "Phone": ["1", "2", "3"], "Service Date": ["2024-01-05", "2024-01-20", "2024-02-01"],
        "Service Month Name": ["January", "January", "February"],
        "Passenger Count": [2, 3, 4], "Booking Status": ["completed", "Cancelled", "COMPLETED"],
    })
    df, rep = clean_company_bookings(raw)
    cols = {c.lower() for c in df.columns}
    assert not {"customer_name", "customer name", "email", "phone"} & cols
    assert set(rep["pii_columns_dropped"]) == {"Customer Name", "Email", "Phone"}   # not "Service Month Name"
    assert rep["status_counts"] == {"Completed": 2, "Cancelled": 1}
    assert df["tourists_served"].sum() == 6


def test_monthly_target_and_country_consistency(frames, monthly):
    bookings, _ = frames
    assert monthly["y"].sum() == bookings.loc[bookings["booking_status"] == "Completed", "passenger_count"].sum()
    assert monthly["date"].is_monotonic_increasing and monthly["date"].diff().dropna().dt.days.between(28, 31).all()
    cm = build_country_monthly(bookings, monthly, country_labels(bookings))
    assert (cm.drop(columns=[c for c in cm.columns if c in ("date", "period")]).sum(axis=1).values == monthly["y"].values).all()
