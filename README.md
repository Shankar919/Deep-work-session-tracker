# Deep Work Session Tracker

A focused-work planner and activity tracker built with React, FastAPI, and SQLite.


Plan a session, start it when you are ready, pause when something interrupts you, and review where your time went afterward. The dashboard shows focused time, paused time, pause reasons, completion rate, and overall session status.

## Features

- Schedule sessions with a title, goal, and duration from 1 to 1440 minutes
- Track sessions through scheduled, active, paused, completed, overdue, interrupted, and abandoned states
- Record pause reasons and resume times
- View focused and paused time for each session
- Review aggregate totals and completion history
- Use FastAPI's interactive Swagger and ReDoc documentation
- Store data locally in SQLite

## Stack

- **Frontend:** React 19, Axios, Create React App
- **Backend:** FastAPI, Pydantic, Uvicorn
- **Database:** SQLite, SQLAlchemy, Alembic
- **Testing:** Pytest and React Testing Library
- **Python client:** Generated package in `deepwork_sdk/`

## Getting Started

### Requirements

- Python 3.11 or newer
- Node.js and npm

### Automatic setup

Run this from the project root on Windows:

```bat
setupdev.bat
```

This creates `env/`, installs the Python dependencies, applies database migrations, and installs the frontend packages.

### Start the application

```bat
runapplication.bat
```

The application opens across two terminal windows:

- Frontend: http://localhost:3000
- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Manual setup

Backend:

```bat
python -m venv env
call env\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m alembic upgrade head
python main.py
```

Frontend, in a separate terminal:

```bat
cd frontend
npm install
npm start
```

The React development server proxies API requests to `http://localhost:8000`.

## Using the Application

1. Enter a session title and a specific goal.
2. Choose a planned duration.
3. Select **Schedule session**.
4. Use **Start** to begin the session.
5. Use **Pause** if you need to stop temporarily and enter a reason.
6. Use **Resume** to continue.
7. Use **Complete** when the session is finished.

The history view updates after each action. For sessions that are still active or paused, focused time is calculated dynamically from stored timestamps.

## Session Rules

| Status | When it is assigned |
| --- | --- |
| `scheduled` | A session has been created but not started |
| `active` | A scheduled session is started, or a paused session is resumed |
| `paused` | An active session is paused |
| `completed` | The session is completed within 110% of its planned duration with no more than three pauses |
| `overdue` | Completion exceeds 110% of the planned duration and the session is not interrupted |
| `interrupted` | The session has more than three pauses |
| `abandoned` | A paused session is completed before it is resumed |

The status checks happen when a session is completed. Completing an unresumed paused session takes precedence over interruption and overdue rules.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/sessions/` | Schedule a session |
| `PATCH` | `/sessions/{session_id}/start` | Start a scheduled session |
| `PATCH` | `/sessions/{session_id}/pause` | Pause an active session |
| `PATCH` | `/sessions/{session_id}/resume` | Resume a paused session |
| `PATCH` | `/sessions/{session_id}/complete` | Complete or abandon a session |
| `GET` | `/sessions/history` | Fetch session history and summary totals |

Example request:

```json
POST /sessions/

{
  "title": "Draft project proposal",
  "goal": "Finish the first two sections",
  "scheduled_duration": 50
}
```

`duration` is accepted as an alias for `scheduled_duration`.

## Data and Migrations

The default database file is [`deepwork.db`](./deepwork.db), configured by `DATABASE_URL` in [`main.py`](./main.py).

Alembic migrations live in `alembic/versions/`. Apply the latest migration with:

```bat
python -m alembic upgrade head
```

Pause and resume timestamps are stored in a separate `interruption_resumptions` table. Backend timestamps are UTC; the frontend displays timestamps in India Standard Time.

[`seed_data.sql`](./seed_data.sql) contains two example scheduled sessions:

```bat
sqlite3 deepwork.db < seed_data.sql
```

## Tests

Backend API tests:

```bat
python -m pytest tests
```

Frontend tests:

```bat
cd frontend
npm test
```

The test suite covers session state transitions, pause and resume behavior, time calculations, validation, and history summaries.

## Python Client

The repository includes a generated Python SDK in [`deepwork_sdk/`](./deepwork_sdk/).

Install it locally:

```bat
cd deepwork_sdk
python -m pip install .
```

Basic usage:

```python
import deepwork_sdk
from deepwork_sdk.api.sessions_api import SessionsApi

configuration = deepwork_sdk.Configuration(host="http://localhost:8000")

with deepwork_sdk.ApiClient(configuration) as api_client:
    sessions = SessionsApi(api_client)
    history = sessions.get_history()
    print(history)
```
