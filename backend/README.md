# BLINK Backend — canonical copy (v1.1.0)

This is the **newer, correct backend copy** (the nested `backend/backend/`
copy from `Backend.zip`). The older outer copy is **not** in this folder —
delete it and use this one only.

## What is new in v1.1.0 — hardware

### My Room (`/room`, all endpoints need a Bearer JWT)
Patient controls the room with his eyes (frontend sends `source: "eye"`).

| Endpoint | What it does |
|---|---|
| `GET /room/state` | Current state of fan, light, door. Creates the 3 devices on first use: fan `off`, light `off`, door `closed`. |
| `GET /room/devices/{fan\|light\|door}` | State of one device. |
| `POST /room/command` | Apply one action and log it. Body: `{"device": "fan", "action": "on", "source": "eye"}`. Fan/light actions: `on`, `off`, `toggle`. Door actions: `open`, `close`, `toggle`. |
| `GET /room/commands?limit=50` | Most recent room actions, newest first. |

### Smart Monitor (`/monitor`, all endpoints need a Bearer JWT)
Vital signs: body temperature (°C) and heart rate (bpm).

| Endpoint | What it does |
|---|---|
| `POST /monitor/vitals` | Store one reading. Body: `{"temperature_c": 36.8, "heart_rate_bpm": 72}`. At least one of the two values is required. Returns the reading with `temperature_flag` / `heart_rate_flag` (`normal` / `low` / `high`). |
| `GET /monitor/vitals/latest` | Newest reading (404 if none yet). |
| `GET /monitor/vitals/history?limit=100` | Recent readings, newest first. |
| `GET /monitor/vitals/summary` | Latest reading, total count, and count of out-of-range readings in the last 24h. |

Reference ranges used only for the flags: temperature 36.0–37.5 °C,
heart rate 60–100 bpm. A flag is **not a diagnosis** — clinical
interpretation belongs to a doctor.

## Database — new tables (created automatically on startup)

`Base.metadata.create_all()` in `app/main.py` creates tables that do
not exist yet, so on a fresh database nothing extra is needed. On an
existing database the same call creates only the 3 new tables.

- `room_devices` — one row per user per device (`fan`, `light`, `door`),
  unique on `(user_id, device_type)`. Columns: `id`, `user_id`,
  `device_type`, `state`, `updated_at`.
- `room_commands` — log of every room action. Columns: `id`, `user_id`,
  `device_type`, `action`, `source` (`eye` / `manual` / `caregiver`),
  `state_after`, `created_at`.
- `vital_readings` — one row per reading. Columns: `id`, `user_id`,
  `temperature_c`, `heart_rate_bpm`, `source`, `recorded_at`, `created_at`.

Auth tables are unchanged: `users`, `email_verification_codes`,
`password_reset_codes`, `revoked_tokens`.

> Note: this backend **stores state and logs commands** — it does not
> talk to the physical fan/light/door or to the sensor directly. The
> hardware gateway (ESP32 / device service) reads the desired state
> from `GET /room/state` or receives commands, and posts vitals to
> `POST /monitor/vitals`. That gateway is the next integration step.

## Run

```bash
cp .env.example .env   # fill in real values first
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Run from this folder (the one containing `.env`), so `app.main` imports
and the `.env` file are found. API docs: http://localhost:8000/docs

## Auth (unchanged)

`POST /auth/register` → `POST /auth/verify-email` →
`POST /auth/login` (JWT, 30 min) → send
`Authorization: Bearer <token>` on `/room/*`, `/monitor/*` and
`GET /auth/me`. Registration accepts Gmail addresses only, as in this
canonical copy.

## Still missing / known limits (from the earlier audit, not fixed here)

- No refresh token: after 30 minutes the user must log in again.
- Register still commits before the verification email is sent.
- No WebSocket hub yet, and no AI proxy — those are integration steps.
- The frontend Room page has light and fan buttons only (no door
  button yet) and no Smart Monitor page yet.
