"""API tests against a throw-away MongoDB database (skipped when MongoDB is not running)."""
import os

import pytest

os.environ["MONGO_DB"] = "ceylongo_demand_test"
os.environ["AUTO_SEED"] = "false"

pymongo = pytest.importorskip("pymongo")
try:
    pymongo.MongoClient(os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=800).admin.command("ping")
except Exception:  # pragma: no cover
    pytest.skip("MongoDB not reachable", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    pymongo.MongoClient().drop_database("ceylongo_demand_test")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_no_forecast_yet(client):
    assert client.get("/api/forecast/latest").status_code == 404


def test_seed_and_summary(client):
    r = client.post("/api/data/seed")
    assert r.status_code == 200
    s = client.get("/api/data/summary").json()
    assert s["bookings"]["count"] > 1000 and s["sltda"]["months"] >= 70


def test_settings_validation(client):
    bad = {"low_upper": 800, "high_lower": 700}
    assert client.put("/api/settings", json=bad).status_code == 422
    ok = client.put("/api/settings", json={"low_upper": 450, "high_lower": 750})
    assert ok.status_code == 200 and ok.json()["low_upper"] == 450
    assert "tertile" in ok.json()["suggestions"] or ok.json()["suggestions"] == {}


def test_bad_upload_rejected(client):
    r = client.post("/api/data/bookings", files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert r.status_code == 422 and "Missing required columns" in r.json()["detail"]
