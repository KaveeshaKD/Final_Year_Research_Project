# CeylonGo / LankaTour360 — Component 1: Travel Budget Prediction

Tourist mobile app + AI model + API for **transport cost prediction and booking**
(Component 1, IT23346608). Built from the `CeylonGo updated.html` prototype and the
*Component 1 Travel Budget Guide*.

```
├── app/        Android app (Kotlin, Jetpack Compose, Material 3)  ← tourist mobile app
└── backend/    Python FastAPI + scikit-learn                       ← AI model + API for app AND web app
```

## How it fits together

```
Tourist mobile app ─┐                                 ┌─► Component 2 (demand)   POST {url}/bookings/events
                    ├─► FastAPI backend (this repo) ──┤
Staff web app ──────┘     │  trained model            └─► Component 3 (safety)   POST {url}/bookings/events
                          └─► PostgreSQL (shared) / SQLite (local)
```

Both apps call the same API. Every price is worked out **on the server** by the trained model,
so the mobile app and the web app always agree.

## AI model

Supervised regression on `dataset new - kavish.xlsx` (5,322 trips, 2020 – Oct 2026).
Time-based split: **train 2020–2025, test on 2026 trips**; settings tuned with 5-fold CV.

| Model (2026 test trips) | MAE (LKR) | RMSE (LKR) | MAPE | R² |
|---|---|---|---|---|
| Linear Regression | 7,195 | 9,934 | 11.0% | 0.951 |
| Random Forest | 5,872 | 8,142 | 6.7% | 0.967 |
| **Gradient Boosting (used)** | **2,899** | **4,511** | **3.3%** | **0.990** |
| Rate card (staff's manual method) | 14,066 | 19,893 | 16.3% | 0.802 |

Targets from the guide (MAPE ≤ 15%, R² ≥ 0.80) are met. The likely range shown to tourists
(±5.3%) is the error that 80% of 2026 trips fall within.

**Any town, not only the 29 in the dataset.** Places are given to the model by *where they
are* (stops per region, how far the trip goes from the pickup, average position of the
destinations), not by name. To check that this works for towns the model has never seen,
every trip visiting a place was removed from training and the model was tested on exactly
those trips:

| Place never seen in training | Test trips | MAPE | R² |
|---|---|---|---|
| Ella | 1,882 | 4.6% | 0.919 |
| Mirissa | 1,356 | 2.9% | 0.992 |
| Jaffna | 137 | 3.4% | 0.979 |
| Sigiriya | 2,426 | 4.2% | 0.951 |
| Arugam Bay | 158 | 2.6% | 0.985 |
| Trincomalee | 210 | 3.1% | 0.984 |
| Nuwara Eliya + Horton Plains | 1,971 | 4.4% | 0.935 |

Average 3.6%: about as accurate as for known places.

What the system works out (the user never types these):
- **Places**: 26,000+ Sri Lankan towns, villages and tourist sites (GeoNames, CC BY 4.0) plus
  the company's 29 popular places, searchable by name (`GET /places?q=`).
- **Road route**: real roads from OSRM (OpenStreetMap routing), with the road shape drawn on
  the map. The company's recorded distances run 5.6% above the shortest road route (driving
  inside towns, to hotels), so road km × 1.056 goes into the model; road and company distances
  agree within 9% on average (`python -m ml.calibrate_roads`). If the router can't be reached,
  straight-line distance × 1.447 is used instead.
- **Best route**: the visiting order of the destinations with the shortest road distance
  (every order tried for up to 8 destinations). The app suggests it when it saves 5 km or more.
- **Small groups in big vehicles**: the company only used a Mini Coach for 9–20 people and a
  Coach for 21+, so a smaller group is priced as the smallest group used for that vehicle
  (the cost of running a vehicle barely depends on how many seats are filled).
- **Season**: per-stop season from region + date (prototype table); trip season = most common
  among destinations; matches the company's labels in 85% of past trips.
- **Fuel price**: CEYPETCO price in force on the start date, from the dataset's price history.
- **Price trend**: driver and vehicle costs rose ~55% from 2020 to 2026. A `trip_time` feature
  lets the model learn this; without it the 2026 MAPE was 8.4% instead of 3.7%.
- **Cost breakdown**: fuel / driver / vehicle hire / tolls are each predicted, scaled to the
  total; the season adjustment = price in this season − price in Shoulder season.
- **Selling price** = cost ÷ (1 − 0.175): the same 17.5% margin on every booking, in whole rupees.

The company trip dataset is **not in this repository** (it stays private). The trained model in
`backend/artifacts/` is included, so both apps work without it. To retrain, put the dataset at
`backend/data/trips.xlsx` (same columns as the company file), then:
```
cd backend
python -m ml.train --data data/trips.xlsx
python -m ml.calibrate_roads          # needs internet: compares road and company distances
```
Rebuild the town list (only if you want a newer GeoNames copy):
download https://download.geonames.org/export/dump/LK.zip, unzip it, then
`python -m ml.build_places path/to/LK.txt`.

## Run it

**Quick start (Windows):** double-click `start-backend.bat`, keep its window open, then press
Run in Android Studio. The staff web app is at **http://localhost:8000/web/** (the script builds
it the first time if Node.js is installed). The script starts the API and keeps the emulator (or a USB phone)
connected to it with `adb reverse`, also after the emulator restarts. If the app says
"Can't reach the CeylonGo server", this window is not open.

### 1. Backend (by hand)
```
cd backend
pip install -r requirements.txt
python -m ml.train            # only needed if artifacts/ is missing or the data changed
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Interactive API docs: http://localhost:8000/docs · Tests: `python -m pytest tests`

By default data goes to a local SQLite file. For the shared team database, copy
`.env.example` to `.env` and set
`DATABASE_URL=postgresql+psycopg://user:pass@host:5432/lankatour360`.

### 2. Mobile app
Open the project in Android Studio and run the `app` configuration. Then forward the port so
the phone/emulator reaches the backend on your laptop:
```
adb reverse tcp:8000 tcp:8000
```
Other options (set in the app under **Profile → Server**): `http://10.0.2.2:8000/` (emulator)
or `http://<laptop-LAN-IP>:8000/` (phone on the same Wi-Fi). Run `adb reverse` again after
restarting the emulator.

## Screens (tourist app)
Home → Plan trip cost → Your estimate → Route map → Confirm booking → Booking confirmed →
My bookings (Upcoming / Saved quotes / Past) → Booking details, and Profile. Prices can be shown
in 11 currencies with live exchange rates. The app contains Component 1 only: no safety map
(Component 3) or demand banners (Component 2). Bookings are still sent to both teammates'
services by the backend, as the guide requires.

### 3. Staff web app
React 19 + TypeScript + Vite, TanStack Query, Leaflet (Esri satellite tiles, as in the prototype).
The backend serves the built app from `web/dist` at `/web/`.
```
cd web
npm install
npm run build       # then open http://localhost:8000/web/
npm run dev         # live-reload while editing: http://localhost:5173/web/
```
For `npm run dev`, copy `web/.env.example` to `web/.env` (`VITE_API_URL=http://localhost:8000`).

## Screens (staff web app)
- **Dashboard** – upcoming bookings, expected profit, quotations waiting for the client, trips
  without a driver, revenue vs cost by month, next trips.
- **Travel Budget Planner** – client details, any town as pickup / destinations / drop-off,
  shorter visiting order, season at each stop, predicted cost with its likely range and all
  three models, cost breakdown, selling price at the fixed 17.5% margin, other vehicles;
  save as draft or mark as sent.
- **Quotations** – filter by status; open, mark sent, accept (creates a booking) or expire.
- **Route Planner** – road route on the map, distance, driving time and day of each leg,
  shortest order, Google Maps link, "Use in quotation".
- **Bookings** – app and staff bookings, filters (incl. new requests), search, CSV export; side
  panel to confirm or decline a request, contact the client, assign the driver and vehicle,
  record the real cost after the trip, complete or cancel.
- **Staff accounts** (administrators) – add staff, reset passwords, disable accounts.
- **Financial Dashboard** – revenue, predicted cost, profit and margin by period, by month,
  by vehicle and by source; low-margin bookings.
- **Model Evaluation** – MAE / RMSE / MAPE / R² of all models, feature importance and the
  never-seen-town test.

### Staff sign-in
The web app opens on a login page. The first administrator is created automatically:
username **`admin`** with the password set as `ADMIN_PASSWORD` in `backend/.env`, or, if
that is empty, a random password shown once in the server window and saved in
`backend/first-admin-password.txt` (git-ignored; delete it after signing in). Change it after
signing in (sidebar → Change password), and add staff under **Staff accounts** (administrators only), where you can also
reset passwords and disable accounts. Passwords are stored as PBKDF2-SHA256 hashes, and sign-in
gives a signed token that lasts 12 hours (`TOKEN_HOURS`). Set your own `SECRET_KEY`,
`ADMIN_USERNAME` and `ADMIN_PASSWORD` in `backend/.env` for a shared server.

Links such as `/web/planner?quote=QT-2026-0001` and `/web/route?booking=BK-2026-0001` open a
saved quotation or booking directly.

### Bookings from the mobile app
1. A tourist books in the app → the booking arrives as **Pending** ("New request" on the web app,
   with a counter in the sidebar and a box on the dashboard; checked every 30 seconds).
   The tourist sees "Awaiting confirmation".
2. Staff open it, check a vehicle and driver are free, and can **contact the client** by email
   (pre-filled with the trip), WhatsApp or phone. The last contact is recorded.
3. Staff **Confirm** (optionally with the driver) or **Decline** (a reason is required). The
   message is shown to the tourist in the app's booking details, with the staff member's name.
4. Confirmed trips can later be marked Completed with the real cost. Declined and cancelled
   bookings are left out of the financial dashboard.

### Notifications to the tourist's phone
When staff **confirm** or **decline** a booking, or assign the driver to a confirmed trip, the
tourist gets a notification: *"Your booking is confirmed ✅ — Hi Emily, your Galle trip is
confirmed!…"*. Tapping it opens the booking. The app asks for permission (Android 13+) after a
booking request, and it can also be turned on under Profile → Notifications.

Two ways the message reaches the phone:

| | How | Delay | Setup |
|---|---|---|---|
| **Push (Firebase Cloud Messaging)** | the server pushes it to the phone | instant, even when the app is closed | see below |
| **Built-in checking** | the app asks `GET /notifications` | when the app opens; about 1 minute while a booking is waiting for staff; otherwise every 15 minutes | none, works now |

Both can run together, and the same message is never shown twice. Messages are stored on
the server (`notifications` table), so a phone that was offline still gets them.

**Turning on instant push (about 10 minutes, free):**
1. In the [Firebase console](https://console.firebase.google.com/) create a project, then
   *Add app → Android* with package name `com.example.travelbudgetprediction`.
2. Download **google-services.json** into the `app/` folder and rebuild the app. The Gradle
   build turns Firebase on by itself when this file is there.
3. *Project settings → Service accounts → Generate new private key*. Save the file in
   `backend/` (for example `backend/firebase-service-account.json`; it is git-ignored) and set
   `FCM_SERVICE_ACCOUNT=firebase-service-account.json` in `backend/.env`.
4. Restart `start-backend.bat`. `GET /notifications/status` then answers `{"push": true}`.

### Profit margin
Every trip, both tourist app bookings and staff quotations, is priced with the same **17.5%
margin**: selling price = predicted cost ÷ 0.825, in whole rupees (`PROFIT_MARGIN` in `.env`).
Staff cannot change it. Open bookings and quotations saved with another margin are re-priced
to 17.5% when the server starts.

## API for the web app (and teammates)

All amounts are **LKR**; `lkr_per_usd` is returned for USD display. 🔒 = staff only: send
`Authorization: Bearer <token>` from `POST /auth/login`.

| Method & path | Used by | What it does |
|---|---|---|
| `POST /budget/predict` | mobile | Trip → cost, range, breakdown, price, vehicle comparison, stops/seasons, road legs, `best_order` |
| `POST /auth/login` · `GET /auth/me` · `POST /auth/password` | web | Staff sign-in (returns a token), who am I, change password |
| `GET/POST /staff/users` · `PATCH /staff/users/{username}` | web (admin) | Staff accounts |
| `POST /staff/budget/predict` 🔒 | web | Same as above (17.5% margin); `all_models: true` → cost from all 3 models |
| `POST /bookings` | mobile | Booking request (server re-prices it) → **Pending**; shared with Components 2 & 3 |
| `GET /bookings?email=` | mobile | The tourist's own bookings (status, staff `client_message`) |
| `GET /bookings?status=&source=&start_from=&start_to=` 🔒 | web | All bookings |
| `GET /bookings/{id}` · `POST /bookings/{id}/cancel` | both | Details / cancel |
| `POST /bookings/{id}/confirm` · `/decline` 🔒 | web | Confirm or decline a Pending booking, `{"message": "...", "driver_name": ...}` |
| `POST /bookings/{id}/contact` 🔒 | web | Record that the client was contacted (Email / WhatsApp / Phone call) |
| `PATCH /bookings/{id}` 🔒 | web | Assign driver, mark completed, record real cost after the trip |
| `POST /quotes` · `GET /quotes` · `PUT/PATCH /quotes/{id}` 🔒 | web | Quotations (Draft / Sent / Expired) |
| `POST /quotes/{id}/accept` 🔒 | web | Accepted quotation becomes a (confirmed) booking |
| `GET /finance/summary?start_from=&start_to=` 🔒 | web | Revenue, cost, profit, margin; monthly, by vehicle, by source; low-margin list |
| `GET /model/metrics` 🔒 | web | Model evaluation page (MAE, RMSE, MAPE, R², feature importance) |
| `GET /places?q=ell&limit=12` | both | Search towns and sites (empty `q` = popular places) |
| `GET /route?places=A&places=B&places=C` | both | Road route in that order (km, hours, road shape per leg) + shortest visiting order |
| `GET /notifications?email=&after_id=` | mobile | Booking notifications for the tourist (confirmed / declined / driver) |
| `POST /devices` · `DELETE /devices/{token}` | mobile | Register / remove the phone's Firebase push token |
| `GET /vehicles` · `GET /fuel-price` · `GET /config` | both | Reference data |
| `GET /demand/level?month=YYYY-MM` | both | From Component 2 when `COMPONENT2_URL` is set; otherwise from trip history |
| `GET /safety/route-risk?places=` | both | From Component 3 when `COMPONENT3_URL` is set |

Booking message sent to Components 2 and 3 (format from the guide, section 7) — kept in the
`integration_outbox` table and retried until their service accepts it:
```json
{"booking_id": "BK-2026-0001", "customer_type": "Foreign Tourist", "country": "United Kingdom",
 "pickup": "Colombo Airport", "destinations": ["Kandy", "Ella", "Yala"], "drop_off": "Colombo Airport",
 "start_date": "2026-12-19", "days": 5, "group_size": 2, "vehicle": "Car", "season": "Peak",
 "distance_km": 617, "status": "Confirmed", "predicted_cost_lkr": 83579, "selling_price_lkr": 101500,
 "predicted_cost_usd": 279, "selling_price_usd": 338}
```

## Known limits
- Trip records are practice data until the company's real records are added (then retrain).
- Road routing uses the public OSRM demo server, which is meant for light use. For production,
  run your own OSRM with the Sri Lanka map (see `.env.example`, `ROUTER_URL`).
- Driving times are OSRM's times × 1.35 for Sri Lankan traffic: an estimate, not a timetable.
- Maps use Esri satellite tiles, which need no key for development. For production, use an ArcGIS key or
  Google Maps. (openstreetmap.org and CARTO tiles refuse keyless app requests.)
- Login is shared across components and not part of Component 1; bookings are linked by email.
- The API allows plain HTTP for local development; serve it over HTTPS in production.
