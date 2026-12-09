from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from app.models.booking import Booking
from app.models.room import Room
from app.models.user import User
from app.services import bookings
from app.utilities.security import encrypt_password


def _future_date(days: int = 21) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(days=days)
    ).strftime("%Y-%m-%d")


def test_coordinator_approval_rejection_override_and_history(test_engine, monkeypatch):
    monkeypatch.setattr(bookings, "default_engine", test_engine)
    monkeypatch.setattr(
        bookings,
        "get_user",
        lambda user_id: {
            "id": user_id,
            "role": "coordinator" if user_id == 9001 else "lecturer",
        },
    )

    with Session(test_engine) as session:
        room = Room(name="UAT Conflict Room", capacity=30)
        lecturer_a = User(
            id=9002,
            username="uat_cohort_a",
            email="uat_cohort_a@example.com",
            password=encrypt_password("uat-password"),
            role="lecturer",
        )
        lecturer_b = User(
            id=9003,
            username="uat_cohort_b",
            email="uat_cohort_b@example.com",
            password=encrypt_password("uat-password"),
            role="lecturer",
        )
        coordinator = User(
            id=9001,
            username="uat_coordinator",
            email="uat_coordinator@example.com",
            password=encrypt_password("uat-password"),
            role="coordinator",
        )
        session.add_all([room, lecturer_a, lecturer_b, coordinator])
        session.commit()
        session.refresh(room)

    preferred_date = _future_date()
    first = bookings.request_booking(
        9002,
        room_id=room.id,
        course_code="UAT-EARLY",
        headcount=15,
        preferred_date=preferred_date,
        start_time="11:00",
        end_time="12:00",
        resources="Projector",
    )
    second = bookings.request_booking(
        9003,
        room_id=room.id,
        course_code="UAT-LATER",
        headcount=25,
        preferred_date=preferred_date,
        start_time="11:30",
        end_time="12:30",
        resources="Video conferencing",
    )
    assert first["ok"] is True
    assert second["ok"] is True

    normal_rejection = bookings.coordinator_reject(
        9001,
        second["booking"]["id"],
    )
    assert normal_rejection["ok"] is True

    with Session(test_engine) as session:
        rejected = session.get(Booking, second["booking"]["id"])
        assert rejected is not None
        assert rejected.status == "rejected"

    approved = bookings.coordinator_override_accept(
        9001,
        first["booking"]["id"],
        coordinator_override=False,
    )
    assert approved["ok"] is True

    with Session(test_engine) as session:
        accepted = session.get(Booking, first["booking"]["id"])
        assert accepted is not None
        assert accepted.status == "accepted"
        assert accepted.confirmation_code

    history = bookings.list_conflict_decisions(
        booking_id=first["booking"]["id"],
    )
    assert history
