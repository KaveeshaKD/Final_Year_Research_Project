"""Monthly aggregation and integration (FR04, FR07).

Turns booking-level records into one observation per month and aligns them with SLTDA
national arrivals, seasons and external-disruption context.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Sri Lanka tourism seasons used throughout the project (SLTDA seasonality sheet).
SEASON_BY_MONTH = {1: "Peak", 2: "Peak", 3: "Peak", 4: "Shoulder", 5: "Low", 6: "Low",
                   7: "Shoulder", 8: "Shoulder", 9: "Low", 10: "Low", 11: "Shoulder", 12: "Peak"}
SEASON_CODE = {"Low": 0, "Shoulder": 1, "Peak": 2}
OTHER = "Other Countries"
LOCAL_LABEL = "Sri Lanka (local)"


def _disruption_flags(label: pd.Series) -> pd.DataFrame:
    s = label.fillna("No Disruption").astype(str).str.lower()
    covid = s.str.contains("covid")
    econ = s.str.contains("economic") | s.str.contains("fuel shortage")
    conflict = s.str.contains("conflict") | s.str.contains("war")
    anyd = ~s.str.contains("no disruption") & ~s.isin(["", "none", "nan"])
    return pd.DataFrame({"dis_covid": covid.astype(int), "dis_econ": econ.astype(int),
                         "dis_conflict": conflict.astype(int), "dis_any": anyd.astype(int)})


def build_monthly(bookings: pd.DataFrame, sltda: pd.DataFrame | None) -> pd.DataFrame:
    """One row per calendar month between the first and last *observed* service month.

    Only Completed/Cancelled/No-show bookings define the observed range: future "Confirmed"
    bookings are on-the-books information, not history.
    """
    b = bookings.copy()
    b["month"] = b["service_date"].dt.to_period("M").dt.to_timestamp()
    observed = b[b["booking_status"].isin(["Completed", "Cancelled", "No-show"])]
    if observed.empty:
        raise ValueError("No completed or cancelled bookings found - cannot build monthly history.")
    idx = pd.date_range(observed["month"].min(), observed["month"].max(), freq="MS")

    done = observed[observed["booking_status"] == "Completed"]
    canc = observed[observed["booking_status"] != "Completed"]
    foreign_mask = ~done["customer_type"].astype(str).str.lower().str.startswith("local")

    g = pd.DataFrame(index=idx)
    g["y"] = done.groupby("month")["tourists_served"].sum()
    g["completed_bookings"] = done.groupby("month").size()
    g["cancelled_bookings"] = canc.groupby("month").size()
    g["foreign_tourists"] = done[foreign_mask].groupby("month")["tourists_served"].sum()
    g["local_tourists"] = done[~foreign_mask].groupby("month")["tourists_served"].sum()
    if "tour_duration_days" in done:
        g["avg_tour_days"] = done.groupby("month")["tour_duration_days"].mean()
    if "lead_time_days" in done:
        g["avg_lead_time"] = done.groupby("month")["lead_time_days"].mean()
    g = g.fillna({c: 0 for c in ["y", "completed_bookings", "cancelled_bookings", "foreign_tourists", "local_tourists"]})
    for c in ["y", "completed_bookings", "cancelled_bookings", "foreign_tourists", "local_tourists"]:
        g[c] = g[c].astype(int)

    tot_b = g["completed_bookings"] + g["cancelled_bookings"]
    g["cancel_rate"] = np.where(tot_b > 0, g["cancelled_bookings"] / tot_b.replace(0, 1), 0.0)
    g["foreign_share"] = np.where(g["y"] > 0, g["foreign_tourists"] / g["y"].replace(0, 1), 0.0)
    g["avg_group_size"] = np.where(g["completed_bookings"] > 0, g["y"] / g["completed_bookings"].replace(0, 1), np.nan)
    g["avg_group_size"] = g["avg_group_size"].ffill().bfill()

    # national arrivals + disruption context
    g["national"] = np.nan
    g["national_imputed"] = 0
    disruption = pd.Series("No Disruption", index=idx, dtype="object")
    if sltda is not None and len(sltda):
        s = sltda.set_index("month")
        g["national"] = s["national_arrivals"].reindex(idx)
        missing = g["national"].isna()
        g.loc[missing, "national_imputed"] = 1
        g["national"] = g["national"].interpolate(limit_direction="both")
        if "disruption" in s:
            disruption = s["disruption"].reindex(idx).astype("object")
    if "external_disruption" in observed:
        comp = observed.groupby("month")["external_disruption"].agg(
            lambda v: v.dropna().mode().iloc[0] if v.notna().any() else None)
        disruption = disruption.where(disruption.notna(), comp.reindex(idx))
    disruption = disruption.fillna("No Disruption")
    g["national"] = g["national"].fillna(0.0)

    g["disruption"] = disruption.values
    flags = _disruption_flags(pd.Series(disruption.values, index=idx))
    for c in flags:
        g[c] = flags[c].values

    g["month_num"] = g.index.month
    g["year"] = g.index.year
    g["season"] = [SEASON_BY_MONTH[m] for m in g.index.month]
    g["period"] = g.index.strftime("%Y-%m")
    g.index.name = "date"
    return g.reset_index()


def country_labels(bookings: pd.DataFrame, top_n: int = 10) -> list[str]:
    """Top source markets by completed tourists (locals shown as 'Sri Lanka (local)') + Other."""
    done = bookings[bookings["booking_status"] == "Completed"]
    share = done.groupby("source_country")["tourists_served"].sum().sort_values(ascending=False)
    share = share.drop(index=[c for c in share.index if str(c).lower() in ("other countries", "other", "unknown")],
                       errors="ignore")
    top = [LOCAL_LABEL if str(c).lower() == "sri lanka" else str(c) for c in share.index[:top_n]]
    return top + [OTHER]


def build_country_monthly(bookings: pd.DataFrame, monthly: pd.DataFrame, countries: list[str]) -> pd.DataFrame:
    """Months x countries matrix of completed tourists; columns sum exactly to monthly y."""
    done = bookings[bookings["booking_status"] == "Completed"].copy()
    done["month"] = done["service_date"].dt.to_period("M").dt.to_timestamp()
    label = done["source_country"].astype(str).where(done["source_country"].astype(str).str.lower() != "sri lanka",
                                                     LOCAL_LABEL)
    done["country"] = np.where(label.isin(countries), label, OTHER)
    piv = done.pivot_table(index="month", columns="country", values="tourists_served", aggfunc="sum", fill_value=0)
    piv = piv.reindex(index=pd.DatetimeIndex(monthly["date"]), columns=countries, fill_value=0).fillna(0).astype(int)
    return piv
