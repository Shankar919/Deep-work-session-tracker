from datetime import datetime, timezone
from enum import Enum
from typing import Generator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AliasChoices, BaseModel, Field, field_serializer, field_validator
from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Text, create_engine, event
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = "sqlite:///./deepwork.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(connection, _record):
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def serialize_utc_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat()


class SessionStatus(str, Enum):
    scheduled = "scheduled"
    active = "active"
    paused = "paused"
    completed = "completed"
    interrupted = "interrupted"
    abandoned = "abandoned"
    overdue = "overdue"


class SessionRecord(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled','active','paused','completed','interrupted','abandoned','overdue')",
            name="ck_sessions_status",
        ),
    )
    id = Column(Integer, primary_key=True, index=True)
    title = Column(Text, nullable=False)
    goal = Column(Text, nullable=True)
    scheduled_duration = Column(Integer, nullable=False)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    status = Column(
        String,
        nullable=False,
        default="scheduled",
    )
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Interruption(Base):
    __tablename__ = "interruptions"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    reason = Column(Text, nullable=False)
    pause_time = Column(DateTime, nullable=False, default=utcnow)


class InterruptionResume(Base):
    __tablename__ = "interruption_resumptions"
    interruption_id = Column(
        Integer,
        ForeignKey("interruptions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    resumed_at = Column(DateTime, nullable=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(
    title="Deep Work Session Tracker",
    version="1.0.0",
    description="Plan, track, pause, resume, and complete focused work sessions.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SessionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str = Field(min_length=1, max_length=1000)
    scheduled_duration: int = Field(
        gt=0,
        le=1440,
        validation_alias=AliasChoices("scheduled_duration", "duration"),
    )

    @field_validator("goal")
    @classmethod
    def goal_must_not_be_blank(cls, value: str) -> str:
        goal = value.strip()
        if not goal:
            raise ValueError("Goal cannot be blank")
        return goal


class PauseRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        reason = value.strip()
        if not reason:
            raise ValueError("Pause reason cannot be blank")
        return reason


class InterruptionResponse(BaseModel):
    id: int
    reason: str
    pause_time: datetime
    resumed_at: datetime | None

    @field_serializer("pause_time", "resumed_at")
    def serialize_times(self, value: datetime | None) -> str | None:
        return serialize_utc_datetime(value)


class SessionResponse(BaseModel):
    id: int
    title: str
    goal: str | None
    scheduled_duration: int
    start_time: datetime | None
    end_time: datetime | None
    status: SessionStatus
    created_at: datetime
    interruptions: list["InterruptionResponse"]

    model_config = {"from_attributes": True}

    @field_serializer("created_at", "start_time", "end_time")
    def serialize_times(self, value: datetime | None) -> str | None:
        return serialize_utc_datetime(value)


class HistoryItem(BaseModel):
    id: int
    title: str
    goal: str | None
    scheduled_duration: int
    status: SessionStatus
    created_at: datetime
    start_time: datetime | None
    end_time: datetime | None
    interruptions: list[InterruptionResponse]
    focused_seconds: int
    paused_seconds: int
    pause_count: int
    focus_snapshot_at: datetime

    @field_serializer("created_at", "start_time", "end_time")
    def serialize_times(self, value: datetime | None) -> str | None:
        return serialize_utc_datetime(value)


class HistorySummary(BaseModel):
    total_sessions: int
    completed_sessions: int
    completion_ratio: float
    total_focused_seconds: int
    total_paused_seconds: int
    total_pauses: int


class HistoryResponse(BaseModel):
    sessions: list[HistoryItem]
    summary: HistorySummary


class ErrorResponse(BaseModel):
    detail: str


SESSION_ACTION_ERRORS = {
    404: {"model": ErrorResponse, "description": "Session not found"},
    409: {"model": ErrorResponse, "description": "Action is not valid for the session state"},
}


def get_session_or_404(db: Session, session_id: int) -> SessionRecord:
    session = db.query(SessionRecord).filter(SessionRecord.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def get_open_interruption(db: Session, session_id: int) -> Interruption | None:
    return (
        db.query(Interruption)
        .outerjoin(
            InterruptionResume,
            InterruptionResume.interruption_id == Interruption.id,
        )
        .filter(
            Interruption.session_id == session_id,
            InterruptionResume.interruption_id.is_(None),
        )
        .order_by(Interruption.pause_time.desc())
        .first()
    )


def build_interruption_responses(
    db: Session,
    interruptions: list[Interruption],
    resumed_at_by_id: dict[int, datetime] | None = None,
) -> list[InterruptionResponse]:
    if not interruptions:
        return []
    if resumed_at_by_id is None:
        interruption_ids = [interruption.id for interruption in interruptions]
        resumes = (
            db.query(InterruptionResume)
            .filter(InterruptionResume.interruption_id.in_(interruption_ids))
            .all()
        )
        resumed_at_by_id = {resume.interruption_id: resume.resumed_at for resume in resumes}
    return [
        InterruptionResponse(
            id=interruption.id,
            reason=interruption.reason,
            pause_time=interruption.pause_time,
            resumed_at=resumed_at_by_id.get(interruption.id),
        )
        for interruption in interruptions
    ]


def build_session_response(db: Session, session: SessionRecord) -> SessionResponse:
    interruptions = (
        db.query(Interruption)
        .filter(Interruption.session_id == session.id)
        .order_by(Interruption.pause_time)
        .all()
    )
    return SessionResponse(
        id=session.id,
        title=session.title,
        goal=session.goal,
        scheduled_duration=session.scheduled_duration,
        start_time=session.start_time,
        end_time=session.end_time,
        status=session.status,
        created_at=session.created_at,
        interruptions=build_interruption_responses(db, interruptions),
    )


@app.post(
    "/sessions/",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["sessions"],
    operation_id="schedule_session",
)
def schedule_session(payload: SessionCreate, db: Session = Depends(get_db)):
    session = SessionRecord(
        title=payload.title.strip(),
        goal=payload.goal,
        scheduled_duration=payload.scheduled_duration,
        status="scheduled",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return build_session_response(db, session)


@app.patch(
    "/sessions/{session_id}/start",
    response_model=SessionResponse,
    tags=["sessions"],
    operation_id="start_session",
    responses=SESSION_ACTION_ERRORS,
)
def start_session(session_id: int, db: Session = Depends(get_db)):
    session = get_session_or_404(db, session_id)
    if session.status != "scheduled":
        raise HTTPException(status_code=409, detail="Only scheduled sessions can be started")
    session.status = "active"
    session.start_time = utcnow()
    db.commit()
    db.refresh(session)
    return build_session_response(db, session)


@app.patch(
    "/sessions/{session_id}/pause",
    response_model=SessionResponse,
    tags=["sessions"],
    operation_id="pause_session",
    responses=SESSION_ACTION_ERRORS,
)
def pause_session(session_id: int, payload: PauseRequest, db: Session = Depends(get_db)):
    session = get_session_or_404(db, session_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Only active sessions can be paused")

    db.add(Interruption(session_id=session.id, reason=payload.reason.strip(), pause_time=utcnow()))
    session.status = "paused"
    db.commit()
    db.refresh(session)
    return build_session_response(db, session)


@app.patch(
    "/sessions/{session_id}/resume",
    response_model=SessionResponse,
    tags=["sessions"],
    operation_id="resume_session",
    responses=SESSION_ACTION_ERRORS,
)
def resume_session(session_id: int, db: Session = Depends(get_db)):
    session = get_session_or_404(db, session_id)
    if session.status != "paused":
        raise HTTPException(status_code=409, detail="Only paused sessions can be resumed")
    interruption = get_open_interruption(db, session.id)
    if interruption is None:
        raise HTTPException(status_code=409, detail="No open pause to resume")
    db.add(InterruptionResume(interruption_id=interruption.id, resumed_at=utcnow()))
    session.status = "active"
    db.commit()
    db.refresh(session)
    return build_session_response(db, session)


@app.patch(
    "/sessions/{session_id}/complete",
    response_model=SessionResponse,
    tags=["sessions"],
    operation_id="complete_session",
    responses=SESSION_ACTION_ERRORS,
)
def complete_session(session_id: int, db: Session = Depends(get_db)):
    session = get_session_or_404(db, session_id)
    if session.status not in {"active", "paused"}:
        raise HTTPException(status_code=409, detail="Only active or paused sessions can be completed")
    now = utcnow()
    if session.status == "paused":
        interruption = get_open_interruption(db, session.id)
        if interruption is None:
            raise HTTPException(status_code=409, detail="No open pause to complete")
        db.add(InterruptionResume(interruption_id=interruption.id, resumed_at=now))
        session.status = "abandoned"
    else:
        pause_count = db.query(Interruption).filter(Interruption.session_id == session.id).count()
        if pause_count > 3:
            session.status = "interrupted"
        elif session.start_time and (now - session.start_time).total_seconds() > session.scheduled_duration * 60 * 1.10:
            session.status = "overdue"
        else:
            session.status = "completed"
    session.end_time = now
    db.commit()
    db.refresh(session)
    return build_session_response(db, session)


@app.get(
    "/sessions/history",
    response_model=HistoryResponse,
    tags=["sessions"],
    operation_id="get_history",
)
def history(db: Session = Depends(get_db)):
    sessions = db.query(SessionRecord).order_by(SessionRecord.created_at.desc()).all()
    interruptions = db.query(Interruption).order_by(Interruption.pause_time).all()
    interruptions_by_session: dict[int, list[Interruption]] = {}
    for interruption in interruptions:
        interruptions_by_session.setdefault(interruption.session_id, []).append(interruption)

    interruption_ids = [interruption.id for interruption in interruptions]
    resumes = (
        db.query(InterruptionResume)
        .filter(InterruptionResume.interruption_id.in_(interruption_ids))
        .all()
        if interruption_ids
        else []
    )
    resumed_at_by_id = {resume.interruption_id: resume.resumed_at for resume in resumes}
    snapshot_time = utcnow()
    snapshot_at = snapshot_time.replace(tzinfo=timezone.utc)
    items: list[HistoryItem] = []
    completed_count = 0
    total_pauses = 0
    total_focused_seconds = 0
    total_paused_seconds = 0

    for session in sessions:
        session_interruptions = interruptions_by_session.get(session.id, [])
        pauses = len(session_interruptions)
        total_pauses += pauses

        focused_seconds = 0
        paused_seconds = 0
        if session.start_time:
            session_end = session.end_time or snapshot_time
            elapsed_seconds = max(0, int((session_end - session.start_time).total_seconds()))
            latest_open_interruption = next(
                (item for item in reversed(session_interruptions) if item.id not in resumed_at_by_id),
                None,
            )
            for interruption in session_interruptions:
                pause_end = resumed_at_by_id.get(interruption.id)
                if pause_end is None:
                    if (
                        interruption is not latest_open_interruption
                        or session.status not in {"paused", "interrupted"}
                        or session.end_time
                    ):
                        continue
                    pause_end = session_end
                pause_end = min(pause_end, session_end)
                paused_seconds += max(0, int((pause_end - interruption.pause_time).total_seconds()))
            focused_seconds = max(0, elapsed_seconds - paused_seconds)
        total_focused_seconds += focused_seconds
        total_paused_seconds += paused_seconds

        if session.status in {"completed", "overdue"}:
            completed_count += 1
        items.append(HistoryItem(
            id=session.id,
            title=session.title,
            goal=session.goal,
            scheduled_duration=session.scheduled_duration,
            status=session.status,
            created_at=session.created_at,
            start_time=session.start_time,
            end_time=session.end_time,
            interruptions=build_interruption_responses(db, session_interruptions, resumed_at_by_id),
            focused_seconds=focused_seconds,
            paused_seconds=paused_seconds,
            pause_count=pauses,
            focus_snapshot_at=snapshot_at,
        ))

    total = len(items)
    completion_ratio = round(completed_count / total, 4) if total else 0.0
    return HistoryResponse(
        sessions=items,
        summary=HistorySummary(
            total_sessions=total,
            completed_sessions=completed_count,
            completion_ratio=completion_ratio,
            total_focused_seconds=total_focused_seconds,
            total_paused_seconds=total_paused_seconds,
            total_pauses=total_pauses,
        ),
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
