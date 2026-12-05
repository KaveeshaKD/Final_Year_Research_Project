"""Settings, read from environment variables (or a .env file next to this backend)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

# Shared PostgreSQL in production, e.g. postgresql+psycopg://user:pass@host:5432/lankatour360
# A local SQLite file is used when nothing is set, so the API runs out of the box.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'ceylongo.db'}")

# Prices are stored in LKR (the model's currency). Clients convert for display.
LKR_PER_USD = float(os.getenv("LKR_PER_USD", "300"))

# Company rule: every booking and quotation is priced with the same 17.5% profit margin
# (margin = profit / selling price, so selling price = cost / (1 - 0.175)).
MARGIN = float(os.getenv("PROFIT_MARGIN", "0.175"))
DEFAULT_MARGIN = MIN_MARGIN = MAX_MARGIN = MARGIN  # older names, kept for API clients
PRICE_ROUNDING_LKR = int(os.getenv("PRICE_ROUNDING_LKR", "0"))  # 0 = whole rupees, margin stays exactly 17.5%

# Staff web app sign-in. SECRET_KEY signs login tokens: set your own in .env for a shared server
# (if empty, a random key is made once and kept in backend/.secret_key).
SECRET_KEY = os.getenv("SECRET_KEY", "")
TOKEN_HOURS = float(os.getenv("TOKEN_HOURS", "12"))
# First administrator, created when there are no staff accounts yet. If ADMIN_PASSWORD is empty a
# random password is made and saved in backend/first-admin-password.txt (never in the code).
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# Push notifications to the tourist app (Firebase Cloud Messaging). Path to the Firebase
# service-account JSON (Firebase console > Project settings > Service accounts > Generate new
# private key). Empty = no push; the app still finds updates by checking GET /notifications.
FCM_SERVICE_ACCOUNT = os.getenv("FCM_SERVICE_ACCOUNT", "")

# Teammates' services. Leave empty until their APIs are running.
COMPONENT2_URL = os.getenv("COMPONENT2_URL", "")  # Tourism Demand Forecasting
COMPONENT3_URL = os.getenv("COMPONENT3_URL", "")  # Tourist Safety Risk Prediction

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
