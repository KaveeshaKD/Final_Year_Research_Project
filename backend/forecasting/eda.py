"""Exploratory data analysis summaries for the dashboard (Section 3.1.3, FR05)."""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _share(series: pd.Series, top: int = 8) -> list[dict]:
    s = series.sort_values(ascending=False)
    tot = s.sum() or 1
    out = [{"name": str(k), "value": int(v), "share": float(v / tot * 100)} for k, v in s.head(top).items()]
    if len(s) > top:
        rest = s.iloc[top:].sum()
        out.append({"name": "Other", "value": int(rest), "share": float(rest / tot * 100)})
    return out


def build_eda(bookings: pd.DataFrame, monthly: pd.DataFrame) -> dict:
    m = monthly.copy()
    normal = m[(m["dis_covid"] == 0) & (m["year"] >= 2023)]
    if len(normal) < 12:
        normal = m

    # seasonality profile: company & national indexed to their yearly mean
    prof = []
    yr_mean = normal.groupby("year")["y"].transform("mean").replace(0, np.nan)
    nyr_mean = normal.groupby("year")["national"].transform("mean").replace(0, np.nan)
    tmp = normal.assign(ci=normal["y"] / yr_mean, ni=normal["national"] / nyr_mean)
    for mn in range(1, 13):
        sub = tmp[tmp["month_num"] == mn]
        prof.append({"month": MONTHS[mn - 1], "company_avg": float(sub["y"].mean()) if len(sub) else None,
                     "company_index": float(sub["ci"].mean()) if len(sub) else None,
                     "national_index": float(sub["ni"].mean()) if len(sub) else None,
                     "season": sub["season"].iloc[0] if len(sub) else None})

    # lagged correlation between national arrivals and company demand (log scale)
    lc = []
    ly, ln = np.log1p(m["y"]), np.log1p(m["national"])
    post = m["date"] >= pd.Timestamp("2022-06-01")
    for lag in range(0, 13):
        full = ly.corr(ln.shift(lag))
        recent = ly[post].corr(ln.shift(lag)[post])
        lc.append({"lag": lag, "corr_all": None if pd.isna(full) else float(full),
                   "corr_recent": None if pd.isna(recent) else float(recent)})

    annual = m.groupby("year").agg(tourists=("y", "sum"), months=("y", "size"), national=("national", "sum"),
                                   cancelled=("cancelled_bookings", "sum"), completed=("completed_bookings", "sum"))
    annual["cancel_rate"] = annual["cancelled"] / (annual["cancelled"] + annual["completed"]).replace(0, 1) * 100
    annual_list = [{"year": int(y), **{k: (float(v) if isinstance(v, (float, np.floating)) else int(v))
                                       for k, v in r.items()}} for y, r in annual.iterrows()]

    done = bookings[bookings["booking_status"] == "Completed"]
    canc = bookings[bookings["booking_status"] == "Cancelled"]
    out = {
        "seasonality": prof,
        "lag_correlation": lc,
        "annual": annual_list,
        "cancel_reasons": _share(canc["cancellation_reason"].value_counts()) if "cancellation_reason" in canc else [],
        "tour_types": _share(done.groupby("tour_type")["tourists_served"].sum()) if "tour_type" in done else [],
        "channels": _share(done.groupby("booking_channel")["tourists_served"].sum()) if "booking_channel" in done else [],
        "vehicles": _share(done.groupby("vehicle_type").size()) if "vehicle_type" in done else [],
        "customer_types": _share(done.groupby("customer_type")["tourists_served"].sum()),
        "lead_time": {
            "median": float(done["lead_time_days"].median()) if "lead_time_days" in done else None,
            "p90": float(done["lead_time_days"].quantile(0.9)) if "lead_time_days" in done else None,
        },
        "disruptions": _disruption_periods(m),
        "summary": {
            "months": int(len(m)), "first": m["period"].iloc[0], "last": m["period"].iloc[-1],
            "bookings": int(len(bookings)), "tourists": int(m["y"].sum()),
            "mean_monthly_recent": float(m["y"].tail(12).mean()),
            "corr_recent_lag0": lc[0]["corr_recent"],
        },
    }
    return out


def _disruption_periods(m: pd.DataFrame) -> list[dict]:
    runs, cur = [], None
    for _, r in m.iterrows():
        if r["dis_any"] == 1:
            if cur and cur["label"] == r["disruption"]:
                cur["end"], cur["months"] = r["period"], cur["months"] + 1
            else:
                cur = {"label": r["disruption"], "start": r["period"], "end": r["period"], "months": 1}
                runs.append(cur)
        else:
            cur = None
    return runs


def operational_profile(bookings: pd.DataFrame, months: int = 12) -> dict:
    """Recent averages used to turn a tourist forecast into planning quantities (vehicles, staff)."""
    done = bookings[bookings["booking_status"] == "Completed"].copy()
    if done.empty:
        return {}
    cutoff = done["service_date"].max() - pd.DateOffset(months=months)
    rec = done[done["service_date"] > cutoff]
    vt = rec.groupby("vehicle_type").size() if "vehicle_type" in rec else pd.Series(dtype=float)
    days = rec["tour_duration_days"].mean() if "tour_duration_days" in rec else 1.0
    return {
        "avg_group_size": float(rec["passenger_count"].mean()),
        "avg_tour_days": float(days) if pd.notna(days) else 1.0,
        "vehicle_mix": {str(k): float(v / vt.sum()) for k, v in vt.items()} if len(vt) else {},
        "window_months": months,
    }
