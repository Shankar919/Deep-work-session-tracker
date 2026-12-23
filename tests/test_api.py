from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import main


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    main.Base.metadata.create_all(bind=test_engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[main.get_db] = override_db
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()


def create_and_start(client, title="Focus", duration=50):
    created = client.post(
        "/sessions/",
        json={"title": title, "goal": "Finish", "scheduled_duration": duration},
    )
    assert created.status_code == 201
    session_id = created.json()["id"]
    started = client.patch(f"/sessions/{session_id}/start")
    assert started.status_code == 200
    return session_id


def test_schedule_start_pause_resume_complete(client):
    created = client.post(
        "/sessions/",
        json={"title": "Focus", "goal": "Finish", "scheduled_duration": 50},
    )
    assert created.status_code == 201
    created_body = created.json()
    session_id = created_body["id"]
    assert created_body["start_time"] is None
    assert created_body["end_time"] is None
    created_at = datetime.fromisoformat(created_body["created_at"])

    started = client.patch(f"/sessions/{session_id}/start")
    assert started.status_code == 200
    started_body = started.json()
    assert started_body["end_time"] is None
    start_time = datetime.fromisoformat(started_body["start_time"])
    assert created_at <= start_time

    paused = client.patch(f"/sessions/{session_id}/pause", json={"reason": "Phone call"})
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    resumed = client.patch(f"/sessions/{session_id}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "active"
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    completed_body = completed.json()
    assert completed_body["status"] == "completed"
    end_time = datetime.fromisoformat(completed_body["end_time"])
    assert start_time <= end_time


def test_four_pauses_marks_interrupted(client):
    session_id = create_and_start(client)
    for pause_number in range(4):
        paused = client.patch(f"/sessions/{session_id}/pause", json={"reason": f"Pause {pause_number + 1}"})
        assert paused.status_code == 200
        assert paused.json()["status"] == "paused"
        resumed = client.patch(f"/sessions/{session_id}/resume")
        assert resumed.status_code == 200
        assert resumed.json()["status"] == "active"
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "interrupted"


def test_exactly_three_pauses_are_not_interrupted(client):
    session_id = create_and_start(client)
    for pause_number in range(3):
        assert client.patch(
            f"/sessions/{session_id}/pause",
            json={"reason": f"Pause {pause_number + 1}"},
        ).status_code == 200
        assert client.patch(f"/sessions/{session_id}/resume").status_code == 200
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"


def test_never_resumed_is_abandoned(client):
    session_id = create_and_start(client)
    client.patch(f"/sessions/{session_id}/pause", json={"reason": "Meeting"})
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "abandoned"


def test_unresumed_pause_takes_precedence_over_interrupted(client):
    session_id = create_and_start(client)
    for pause_number in range(4):
        assert client.patch(
            f"/sessions/{session_id}/pause",
            json={"reason": f"Pause {pause_number + 1}"},
        ).status_code == 200
        if pause_number < 3:
            assert client.patch(f"/sessions/{session_id}/resume").status_code == 200
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "abandoned"


def test_paused_again_after_resume_is_abandoned(client):
    session_id = create_and_start(client)
    client.patch(f"/sessions/{session_id}/pause", json={"reason": "First pause"})
    client.patch(f"/sessions/{session_id}/resume")
    client.patch(f"/sessions/{session_id}/pause", json={"reason": "Second pause"})
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "abandoned"


def test_cannot_pause_scheduled_session(client):
    created = client.post(
        "/sessions/",
        json={"title": "Focus", "goal": "Finish", "scheduled_duration": 50},
    )
    session_id = created.json()["id"]
    response = client.patch(f"/sessions/{session_id}/pause", json={"reason": "Early"})
    assert response.status_code == 409


def test_pause_only_allowed_when_active(client):
    session_id = create_and_start(client)
    assert client.patch(
        f"/sessions/{session_id}/pause",
        json={"reason": "First pause"},
    ).status_code == 200
    response = client.patch(f"/sessions/{session_id}/pause", json={"reason": "Second pause"})
    assert response.status_code == 409
    assert response.json()["detail"] == "Only active sessions can be paused"


@pytest.mark.parametrize("goal", [None, "", "   "])
def test_schedule_requires_nonblank_goal(client, goal):
    payload = {"title": "Focus", "duration": 25}
    if goal is not None:
        payload["goal"] = goal
    response = client.post("/sessions/", json=payload)
    assert response.status_code == 422


def test_pause_reason_must_not_be_blank(client):
    session_id = create_and_start(client)
    response = client.patch(f"/sessions/{session_id}/pause", json={"reason": "   "})
    assert response.status_code == 422
    assert "Pause reason cannot be blank" in response.json()["detail"][0]["msg"]


def test_history_reports_focus_pause_times_and_reasons(client, monkeypatch):
    current_time = [main.datetime(2026, 12, 22, 10, 0, 0)]
    monkeypatch.setattr(main, "utcnow", lambda: current_time[0])

    session_id = create_and_start(client, duration=20)
    current_time[0] += timedelta(minutes=2)
    assert client.patch(f"/sessions/{session_id}/pause", json={"reason": "Call"}).status_code == 200
    current_time[0] += timedelta(minutes=3)
    assert client.patch(f"/sessions/{session_id}/resume").status_code == 200
    current_time[0] += timedelta(minutes=2)
    assert client.patch(f"/sessions/{session_id}/pause", json={"reason": "Chat"}).status_code == 200
    current_time[0] += timedelta(minutes=3)
    assert client.patch(f"/sessions/{session_id}/resume").status_code == 200
    current_time[0] += timedelta(minutes=5)
    assert client.patch(f"/sessions/{session_id}/complete").status_code == 200

    response = client.get("/sessions/history")
    assert response.status_code == 200
    body = response.json()
    session = body["sessions"][0]
    assert session["focused_seconds"] == 9 * 60
    assert session["paused_seconds"] == 6 * 60
    assert [item["reason"] for item in session["interruptions"]] == ["Call", "Chat"]
    assert body["summary"]["total_focused_seconds"] == 9 * 60
    assert body["summary"]["total_paused_seconds"] == 6 * 60
    assert body["summary"]["total_pauses"] == 2
    assert body["summary"]["completion_ratio"] == 1


@pytest.mark.parametrize(("elapsed_minutes", "expected_status"), [(55, "completed"), (56, "overdue")])
def test_completion_time_boundary(client, monkeypatch, elapsed_minutes, expected_status):
    now = [datetime(2026, 12, 22, 10, 0, 0)]
    monkeypatch.setattr(main, "utcnow", lambda: now[0])
    session_id = create_and_start(client, duration=50)
    now[0] += timedelta(minutes=elapsed_minutes)
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == expected_status


def test_interrupted_takes_precedence_over_overdue(client, monkeypatch):
    now = [datetime(2026, 12, 22, 10, 0, 0)]
    monkeypatch.setattr(main, "utcnow", lambda: now[0])
    session_id = create_and_start(client, duration=50)
    for pause_number in range(4):
        now[0] += timedelta(minutes=1)
        assert client.patch(
            f"/sessions/{session_id}/pause",
            json={"reason": f"Pause {pause_number + 1}"},
        ).status_code == 200
        now[0] += timedelta(minutes=1)
        assert client.patch(f"/sessions/{session_id}/resume").status_code == 200
    now[0] += timedelta(minutes=50)
    completed = client.patch(f"/sessions/{session_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "interrupted"


def test_history(client):
    create_and_start(client)
    response = client.get("/sessions/history")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["total_sessions"] == 1
    assert len(body["sessions"]) == 1


def test_missing_session_returns_documented_404(client):
    response = client.patch("/sessions/999/start")
    assert response.status_code == 404
    assert response.json()["detail"] == "Session not found"


def test_openapi_tags_operation_ids_errors_and_status_enum():
    schema = main.app.openapi()
    expected_operations = {
        ("/sessions/", "post"): "schedule_session",
        ("/sessions/{session_id}/start", "patch"): "start_session",
        ("/sessions/{session_id}/pause", "patch"): "pause_session",
        ("/sessions/{session_id}/resume", "patch"): "resume_session",
        ("/sessions/{session_id}/complete", "patch"): "complete_session",
        ("/sessions/history", "get"): "get_history",
    }
    for (path, method), operation_id in expected_operations.items():
        operation = schema["paths"][path][method]
        assert operation["tags"] == ["sessions"]
        assert operation["operationId"] == operation_id
    for path in (
        "/sessions/{session_id}/start",
        "/sessions/{session_id}/pause",
        "/sessions/{session_id}/resume",
        "/sessions/{session_id}/complete",
    ):
        responses = schema["paths"][path]["patch"]["responses"]
        assert "404" in responses
        assert "409" in responses
    session_create_fields = schema["components"]["schemas"]["SessionCreate"]["properties"]
    assert "scheduled_duration" in session_create_fields
    assert "duration" not in session_create_fields
    assert set(schema["components"]["schemas"]["SessionCreate"]["required"]) == {
        "title", "goal", "scheduled_duration"
    }
    assert schema["components"]["schemas"]["SessionStatus"]["enum"] == [
        "scheduled", "active", "paused", "completed", "interrupted", "abandoned", "overdue"
    ]


def test_session_and_interruption_database_columns_and_constraints():
    assert list(main.SessionRecord.__table__.columns.keys()) == [
        "id", "title", "goal", "scheduled_duration", "start_time", "end_time", "status", "created_at"
    ]
    assert list(main.Interruption.__table__.columns.keys()) == [
        "id", "session_id", "reason", "pause_time"
    ]
    status_check = next(
        constraint
        for constraint in main.SessionRecord.__table__.constraints
        if isinstance(constraint, main.CheckConstraint)
    )
    assert "overdue" in str(status_check.sqltext)
    foreign_key = next(iter(main.Interruption.__table__.foreign_keys))
    assert foreign_key.target_fullname == "sessions.id"
    assert foreign_key.ondelete == "CASCADE"
