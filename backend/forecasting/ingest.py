"""Data import and cleaning.

FR01 Company data import, FR02 National (SLTDA) data import, FR03 Data preprocessing,
NFR10 Data privacy (personally identifiable columns are dropped on import).

Both loaders accept .xlsx/.xls/.csv files and tolerate different column spellings, so
the company can upload its own exports without reformatting them.
"""
from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------

def _norm(col: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(col).lower()).strip()


def read_table(content: bytes, filename: str, sheet: str | int | None = None) -> dict[str, pd.DataFrame]:
    """Read an uploaded file into {sheet_name: DataFrame}. CSV files give one sheet."""
    name = filename.lower()
    if name.endswith(".csv"):
        return {"csv": pd.read_csv(io.BytesIO(content))}
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(io.BytesIO(content), sheet_name=sheet if sheet is not None else None)
    raise ValueError("Unsupported file type. Upload an .xlsx, .xls or .csv file.")


PII_PATTERN = re.compile(
    r"^name$|\b(customer|guest|passenger|tourist|client|traveller|traveler|first|last|full|contact|driver) name\b"
    r"|\b(email|e mail|phone|mobile|telephone|passport|nic|address|whatsapp)\b"
)

# canonical column -> accepted spellings (already normalised with _norm)
COMPANY_ALIASES: dict[str, list[str]] = {
    "booking_date": ["booking date", "booked on", "booked date", "reservation date"],
    "service_date": ["service date", "travel date", "tour date", "start date", "pickup date", "arrival date"],
    "passenger_count": ["passenger count", "passengers", "pax", "no of passengers", "travellers", "travelers"],
    "booking_status": ["booking status", "status"],
    "cancellation_date": ["cancellation date", "cancelled on", "cancel date"],
    "cancellation_reason": ["cancellation reason", "cancel reason", "reason"],
    "customer_type": ["customer type", "tourist type"],
    "source_country": ["customer source country", "source country", "country", "nationality", "source market"],
    "booking_channel": ["booking channel", "channel", "source channel"],
    "tour_type": ["tour type", "package", "tour package", "service type"],
    "tour_duration_days": ["tour duration days", "tour duration", "duration days", "days"],
    "vehicle_type": ["vehicle type", "vehicle"],
    "external_disruption": ["external disruption", "disruption"],
}
COMPANY_REQUIRED = ["service_date", "passenger_count", "booking_status"]


def _map_columns(df: pd.DataFrame, aliases: dict[str, list[str]]) -> dict[str, str]:
    normed = {_norm(c): c for c in df.columns}
    mapping: dict[str, str] = {}
    for canon, options in aliases.items():
        for opt in [canon.replace("_", " ")] + options:
            if opt in normed and normed[opt] not in mapping.values():
                mapping[canon] = normed[opt]
                break
    return mapping


def normalise_status(value: Any) -> str:
    s = str(value).strip().lower()
    if "cancel" in s:
        return "Cancelled"
    if "no show" in s or "noshow" in s or "no-show" in s:
        return "No-show"
    if any(k in s for k in ("complet", "served", "done", "finished", "travelled", "traveled")):
        return "Completed"
    if any(k in s for k in ("confirm", "pending", "booked", "reserved", "upcoming")):
        return "Confirmed"
    return "Unknown"


# --------------------------------------------------------------------------------------
# company bookings
# --------------------------------------------------------------------------------------

def clean_company_bookings(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Standardise a booking export into the canonical schema and return a quality report.

    Target definition (kept consistent everywhere, FR04 / NFR07):
        tourists_served = passenger_count when booking_status == "Completed", else 0.
    Cancelled, no-show and still-open bookings are *not* counted as tourists served.
    """
    report: dict[str, Any] = {"rows_received": int(len(raw))}
    raw = raw.dropna(how="all")
    mapping = _map_columns(raw, COMPANY_ALIASES)
    missing = [c for c in COMPANY_REQUIRED if c not in mapping]
    if missing:
        raise ValueError(
            "Missing required columns: " + ", ".join(m.replace("_", " ").title() for m in missing)
            + ". Found: " + ", ".join(map(str, raw.columns))
        )

    pii = [c for c in raw.columns if PII_PATTERN.search(_norm(c)) and c not in mapping.values()]
    report["pii_columns_dropped"] = pii

    df = pd.DataFrame({canon: raw[src] for canon, src in mapping.items()})
    report["columns_mapped"] = {k: str(v) for k, v in mapping.items()}

    # dates
    for col in ("booking_date", "service_date", "cancellation_date"):
        if col in df:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    bad_service = int(df["service_date"].isna().sum())
    df = df[df["service_date"].notna()]

    # passenger counts
    df["passenger_count"] = pd.to_numeric(df["passenger_count"], errors="coerce")
    bad_pax = int((df["passenger_count"].isna() | (df["passenger_count"] <= 0)).sum())
    df = df[df["passenger_count"].notna() & (df["passenger_count"] > 0)]
    df["passenger_count"] = df["passenger_count"].round().astype(int)

    # text columns
    for col in ("cancellation_reason", "customer_type", "source_country", "booking_channel",
                "tour_type", "vehicle_type", "external_disruption"):
        if col in df:
            df[col] = df[col].astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA})
    if "source_country" not in df:
        df["source_country"] = "Unknown"
    df["source_country"] = df["source_country"].fillna("Unknown")
    if "customer_type" not in df:
        df["customer_type"] = np.where(df["source_country"].str.lower().eq("sri lanka"), "Local", "Foreign Tourist")
    df["customer_type"] = df["customer_type"].fillna("Unknown")

    df["booking_status"] = df["booking_status"].map(normalise_status)
    report["status_counts"] = {k: int(v) for k, v in df["booking_status"].value_counts().items()}

    if "tour_duration_days" in df:
        df["tour_duration_days"] = pd.to_numeric(df["tour_duration_days"], errors="coerce")

    if "booking_date" in df:
        neg = df["booking_date"].notna() & (df["booking_date"] > df["service_date"])
        report["booking_after_service_fixed"] = int(neg.sum())
        df.loc[neg, "booking_date"] = df.loc[neg, "service_date"]
        df["lead_time_days"] = (df["service_date"] - df["booking_date"]).dt.days

    before = len(df)
    df = df.drop_duplicates()
    report["duplicates_removed"] = int(before - len(df))
    report["invalid_service_dates_removed"] = bad_service
    report["invalid_passenger_counts_removed"] = bad_pax

    df["tourists_served"] = np.where(df["booking_status"].eq("Completed"), df["passenger_count"], 0).astype(int)
    df = df.sort_values("service_date").reset_index(drop=True)

    report["rows_kept"] = int(len(df))
    report["service_date_range"] = [
        df["service_date"].min().strftime("%Y-%m-%d") if len(df) else None,
        df["service_date"].max().strftime("%Y-%m-%d") if len(df) else None,
    ]
    report["missing_values"] = {k: int(v) for k, v in df.isna().sum().items() if v and k != "cancellation_date"}
    report["total_tourists_served"] = int(df["tourists_served"].sum())
    return df, report


# --------------------------------------------------------------------------------------
# SLTDA national arrivals
# --------------------------------------------------------------------------------------

_DERIVED_WORDS = ("previous", "two months", "same month", "rolling", "total", "growth", "change", "share", "pattern")


def clean_sltda(sheets: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Extract monthly national arrivals (+ arrivals by country) from an SLTDA workbook/CSV.

    Accepts the project's SLTDA.xlsx ("Monthly Training Data" sheet) or any table with a month
    column and a total-arrivals column. Derived columns (lags, rolling means) are ignored: the
    engine recomputes them itself so they are always leakage-safe.
    """
    chosen_name, chosen = None, None
    for name, sh in sheets.items():
        cols = {_norm(c) for c in sh.columns}
        if any("arrival" in c for c in cols) and (
            {"month start date", "month", "date", "period"} & cols or {"year", "month number"} <= cols
        ):
            chosen_name, chosen = name, sh
            break
    if chosen is None:
        raise ValueError("Could not find a sheet with a month column and a tourist-arrivals column.")

    normed = {_norm(c): c for c in chosen.columns}
    if "month start date" in normed:
        month = pd.to_datetime(chosen[normed["month start date"]], errors="coerce")
    elif "period" in normed:
        month = pd.to_datetime(chosen[normed["period"]].astype(str), errors="coerce")
    elif "date" in normed:
        month = pd.to_datetime(chosen[normed["date"]], errors="coerce")
    elif {"year", "month number"} <= set(normed):
        month = pd.to_datetime(dict(year=chosen[normed["year"]], month=chosen[normed["month number"]], day=1),
                               errors="coerce")
    else:
        month = pd.to_datetime(chosen[normed["month"]].astype(str), errors="coerce")

    total_col = next((normed[c] for c in ("total tourist arrivals", "tourist arrivals", "total arrivals", "arrivals")
                      if c in normed), None)
    if total_col is None:
        raise ValueError("No total tourist-arrivals column found (expected e.g. 'Total Tourist Arrivals').")

    out = pd.DataFrame({"month": month.dt.to_period("M").dt.to_timestamp(),
                        "national_arrivals": pd.to_numeric(chosen[total_col], errors="coerce")})

    countries = {}
    for c in chosen.columns:
        n = _norm(c)
        m = re.fullmatch(r"(.+) arrivals", n)
        if m and not any(w in n for w in _DERIVED_WORDS) and c != total_col:
            countries[str(c).rsplit(" ", 1)[0].strip()] = c
    for country, col in countries.items():
        out[f"nat_{country}"] = pd.to_numeric(chosen[col], errors="coerce")

    if "external disruption" in normed:
        out["disruption"] = chosen[normed["external disruption"]].astype("string").fillna("No Disruption")
    if "tourism season" in normed:
        out["season"] = chosen[normed["tourism season"]].astype("string")

    rows_in = len(out)
    out = out[out["month"].notna()].drop_duplicates("month", keep="last").sort_values("month").reset_index(drop=True)
    report = {
        "sheet_used": str(chosen_name),
        "rows_received": int(rows_in),
        "months_kept": int(len(out)),
        "month_range": [out["month"].min().strftime("%Y-%m"), out["month"].max().strftime("%Y-%m")] if len(out) else None,
        "countries": list(countries.keys()),
        "missing_arrivals": int(out["national_arrivals"].isna().sum()),
    }
    return out, report
