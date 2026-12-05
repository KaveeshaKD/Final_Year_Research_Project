import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["COMPONENT2_URL"] = ""
os.environ["COMPONENT3_URL"] = ""
os.environ["ADMIN_PASSWORD"] = TEST_ADMIN_PASSWORD = "test-admin-password-1"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

EMILY = {
    "pickup": "Colombo Airport", "destinations": ["Kandy", "Ella", "Yala"], "dropoff": "Colombo Airport",
    "start_date": "2026-12-12", "days": 6, "group_size": 4, "vehicle": "Van",
}


def client():
    return TestClient(app)


def staff(c) -> TestClient:
    """Sign in as the default administrator; later requests on `c` carry the token."""
    r = c.post("/auth/login", json={"username": "admin", "password": TEST_ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


def test_predict_example_trip():
    with client() as c:
        r = c.post("/budget/predict", json=EMILY)
        assert r.status_code == 200, r.text
        p = r.json()
        # The guide's example: about 682 km, Peak season in December.
        assert 600 < p["distance_km"] < 760
        assert p["season"] == "Peak"
        assert p["fuel_type"] == "Auto Diesel"
        # Breakdown adds up to the predicted cost.
        assert abs(sum(b["lkr"] for b in p["breakdown"]) - p["cost_lkr"]) < 1
        # Company rule: 17.5% margin on every trip, price = cost / (1 - 0.175) in whole rupees.
        assert abs(p["margin"] - 0.175) < 0.0001
        assert abs(p["selling_price_lkr"] - p["cost_lkr"] / 0.825) <= 0.5
        assert p["cost_low_lkr"] < p["cost_lkr"] < p["cost_high_lkr"]
        cars = {v["vehicle"]: v for v in p["vehicles"]}
        assert cars["Car"]["fits"] is False and cars["Van"]["fits"] is True
        assert cars["Coach"]["cost_lkr"] > cars["Van"]["cost_lkr"]
        assert [s["role"] for s in p["stops"]] == ["pickup", "destination", "destination", "destination", "dropoff"]
        assert len(p["legs"]) == 4


def test_bad_trips_are_rejected():
    with client() as c:
        assert c.post("/budget/predict", json={**EMILY, "vehicle": "Car"}).status_code == 422  # 4 people in a car
        assert c.post("/budget/predict", json={**EMILY, "destinations": ["Atlantis"]}).status_code == 422
        assert c.post("/budget/predict", json={**EMILY, "destinations": []}).status_code == 422  # airport -> airport
        assert c.post("/budget/predict", json={**EMILY, "days": 0}).status_code == 422


def test_staff_prices_use_the_same_margin():
    with client() as c:
        assert c.post("/staff/budget/predict", json=EMILY).status_code == 401
        staff(c)
        # A margin or price sent by the web app is ignored: always 17.5%.
        p = c.post("/staff/budget/predict", json={**EMILY, "margin": 0.10, "selling_price_lkr": 1, "all_models": True}).json()
        assert abs(p["margin"] - 0.175) < 0.0001 and p["margin_ok"] is True
        assert set(p["all_models"]) == {"Linear Regression", "Random Forest", "Gradient Boosting"}


def test_staff_login():
    with client() as c:
        assert c.post("/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
        for path in ["/quotes", "/bookings", "/finance/summary", "/model/metrics", "/staff/users"]:
            assert c.get(path).status_code == 401, path
        assert c.get("/bookings", headers={"Authorization": "Bearer forged.token"}).status_code == 401
        staff(c)
        assert c.get("/auth/me").json()["role"] == "Admin"
        r = c.post("/staff/users", json={"username": "nimal", "full_name": "Nimal Perera", "password": "kandy-2026!"})
        assert r.status_code == 201, r.text
        c2 = TestClient(app)
        t = c2.post("/auth/login", json={"username": "Nimal", "password": "kandy-2026!"}).json()["token"]
        c2.headers["Authorization"] = "Bearer " + t
        assert c2.get("/quotes").status_code == 200
        assert c2.get("/staff/users").status_code == 403  # not an admin
        # Changing the password ends the old session.
        assert c2.post("/auth/password", json={"current_password": "kandy-2026!", "new_password": "galle-2027!"}).status_code == 200
        assert TestClient(app).get("/quotes", headers={"Authorization": "Bearer " + t}).status_code == 401


def test_booking_flow_and_finance():
    with client() as c:
        body = {**EMILY, "lead_traveller": "Emily Johnson", "email": "emily@example.com",
                "phone": "+44 7700 900123", "flight_no": "UL 504", "country": "United Kingdom"}
        r = c.post("/bookings", json=body)
        assert r.status_code == 201, r.text
        b = r.json()
        assert b["id"].startswith("BK-") and b["status"] == "Pending" and b["source"] == "Mobile app"
        assert b["destinations"] == ["Kandy", "Ella", "Yala"]

        mine = c.get("/bookings", params={"email": "EMILY@example.com"}).json()  # tourist app, no sign-in
        assert [x["id"] for x in mine] == [b["id"]]
        assert c.get(f"/bookings/{b['id']}").json()["lead_traveller"] == "Emily Johnson"

        assert c.post(f"/bookings/{b['id']}/confirm", json={}).status_code == 401
        staff(c)
        assert c.post(f"/bookings/{b['id']}/decline", json={}).status_code == 422  # needs a reason
        r = c.post(f"/bookings/{b['id']}/confirm", json={"message": "See you at the airport!", "driver_name": "Sunil"}).json()
        assert r["status"] == "Confirmed" and r["handled_by"] == "Administrator" and r["driver_name"] == "Sunil"
        assert c.post(f"/bookings/{b['id']}/decline", json={"message": "x"}).status_code == 409
        assert c.post(f"/bookings/{b['id']}/contact", json={"channel": "WhatsApp", "note": "Sent pickup time"}).json()["last_contact"].startswith("WhatsApp by Administrator")
        assert c.get(f"/bookings/{b['id']}").json()["client_message"] == "See you at the airport!"

        s = c.get("/finance/summary").json()
        assert s["totals"]["bookings"] == 1
        assert abs(s["totals"]["profit_lkr"] - b["profit_lkr"]) < 1

        assert c.post(f"/bookings/{b['id']}/cancel").json()["status"] == "Cancelled"
        assert c.get("/finance/summary").json()["totals"]["bookings"] == 0

        # A declined booking is not counted either.
        d = c.post("/bookings", json={**body, "start_date": "2027-01-10"}).json()
        r = c.post(f"/bookings/{d['id']}/decline", json={"message": "No van free on those dates"}).json()
        assert r["status"] == "Declined" and r["client_message"] == "No van free on those dates"
        assert c.get("/finance/summary").json()["totals"]["bookings"] == 0


def test_quote_accept_becomes_booking():
    with client() as c:
        staff(c)
        q = c.post("/quotes", json={**EMILY, "client_name": "Lukas Meyer", "margin": 0.18, "status": "Sent"}).json()
        assert q["id"].startswith("QT-") and abs(q["margin"] - 0.175) < 0.0001
        b = c.post(f"/quotes/{q['id']}/accept").json()
        assert b["source"] == "Staff quote" and b["quote_id"] == q["id"] and b["status"] == "Confirmed"
        assert c.get(f"/quotes/{q['id']}").json()["status"] == "Accepted"


def test_meta_endpoints():
    with client() as c:
        staff(c)
        m = c.get("/model/metrics").json()
        assert m["best_model"] in m["models"]
        assert m["models"][m["best_model"]]["mape"] <= 15 and m["models"][m["best_model"]]["r2"] >= 0.8
        assert any(p["name"] == "Colombo Airport" for p in c.get("/places").json())
        assert c.get("/demand/level", params={"month": "2026-12"}).json()["level"] in {"High", "Medium", "Low"}
        assert c.get("/safety/route-risk", params={"places": "Kandy,Ella"}).json()["available"] is False
        assert c.get("/fuel-price", params={"fuel_type": "Auto Diesel", "on": "2026-12-12"}).json()["price_lkr"] > 0


def test_any_town_and_road_route():
    with client() as c:
        hits = c.get("/places", params={"q": "weligama"}).json()
        assert hits[0]["name"] == "Weligama" and hits[0]["district"] == "Matara"
        assert c.get("/places").json()[0]["popular"] is True
        # Weligama, Haputale area towns etc. are not in the trip dataset.
        trip = {**EMILY, "destinations": ["Weligama", "Ella", "Kandy"], "days": 7}
        p = c.post("/budget/predict", json=trip).json()
        assert p["cost_lkr"] > 0 and p["stops"][1]["name"] == "Weligama"
        if p["on_roads"]:  # router reachable: real road geometry, many points per leg
            assert all(len(l["path"]) > 10 for l in p["legs"])
            # Kandy -> Ella -> Weligama -> airport is shorter than the order typed.
            assert p["best_order"] and p["best_order"]["saves_km"] > 0


def test_route_endpoint():
    with client() as c:
        r = c.get("/route", params=[("places", "Colombo Airport"), ("places", "Kandy"), ("places", "Galle")]).json()
        assert len(r["legs"]) == 2 and r["distance_km"] > 150


def test_quote_edit_and_accept():
    with client() as c:
        staff(c)
        q = c.post("/quotes", json={**EMILY, "client_name": "Lukas Meyer", "selling_price_lkr": 200000}).json()
        assert q["status"] == "Draft" and abs(q["margin"] - 0.175) < 0.0001
        q2 = c.put(f"/quotes/{q['id']}", json={**EMILY, "days": 7, "client_name": "Lukas Meyer", "status": "Sent"}).json()
        assert q2["id"] == q["id"] and q2["days"] == 7 and q2["status"] == "Sent"
        b = c.post(f"/quotes/{q['id']}/accept").json()
        assert b["source"] == "Staff quote" and b["lead_traveller"] == "Lukas Meyer"
        assert c.put(f"/quotes/{q['id']}", json={**EMILY, "client_name": "X"}).status_code == 409


def test_tourist_is_notified():
    with client() as c:
        body = {**EMILY, "lead_traveller": "Mia Chen", "email": "Mia@Example.com", "phone": "+61 400 000 000"}
        b = c.post("/bookings", json=body).json()
        assert c.post("/devices", json={"token": "x" * 40, "email": "mia@example.com"}).status_code == 204
        assert c.get("/notifications", params={"email": "mia@example.com"}).json() == []
        staff(c)
        c.post(f"/bookings/{b['id']}/confirm", json={"message": "See you soon!"})
        n = c.get("/notifications", params={"email": "MIA@example.com"}).json()
        assert len(n) == 1 and n[0]["kind"] == "confirmed" and n[0]["booking_id"] == b["id"] and n[0]["body"] == "See you soon!"
        c.patch(f"/bookings/{b['id']}", json={"driver_name": "Sunil Silva", "vehicle_detail": "Toyota KDH"})
        n2 = c.get("/notifications", params={"email": "mia@example.com", "after_id": n[0]["id"]}).json()
        assert [x["kind"] for x in n2] == ["driver"] and "Sunil Silva" in n2[0]["body"]
        assert c.get("/notifications/status").json() == {"push": False}


def test_push_is_sent_with_firebase(monkeypatch):
    """With Firebase set up, confirming sends a data message to the tourist's phone (FCM is faked here)."""
    from app import notify

    class Creds:
        valid, token = True, "fake-access-token"

    sent = []

    def fake_post(url, json, headers, timeout):
        sent.append((url, json, headers))
        status = 404 if json["message"]["token"].startswith("old") else 200
        return type("R", (), {"status_code": status, "text": "UNREGISTERED" if status == 404 else "{}"})()

    monkeypatch.setattr(notify, "_fcm", lambda: (Creds(), "ceylongo-test"))
    monkeypatch.setattr(notify.httpx, "post", fake_post)
    with client() as c:
        b = c.post("/bookings", json={**EMILY, "lead_traveller": "Leo Park", "email": "leo@example.com"}).json()
        c.post("/devices", json={"token": "new-" + "a" * 40, "email": "leo@example.com"})
        c.post("/devices", json={"token": "old-" + "b" * 40, "email": "LEO@example.com"})
        staff(c)
        c.post(f"/bookings/{b['id']}/confirm", json={"message": "All set!"})
        assert len(sent) == 2
        url, msg, headers = sent[0]
        assert url == "https://fcm.googleapis.com/v1/projects/ceylongo-test/messages:send"
        assert headers["Authorization"] == "Bearer fake-access-token"
        data = msg["message"]["data"]
        assert data["booking_id"] == b["id"] and data["kind"] == "confirmed" and data["body"] == "All set!"
        assert msg["message"]["android"]["priority"] == "high"
        # The token FCM no longer knows was removed; the next push goes to one phone only.
        sent.clear()
        c.patch(f"/bookings/{b['id']}", json={"driver_name": "Kamal"})
        assert len(sent) == 1 and sent[0][1]["message"]["data"]["kind"] == "driver"
