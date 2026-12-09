from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from app.models.booking import Booking
from app.models.room import Room
from app.models.user import User
from app.services import bookings
from app.utilities.security import encrypt_password, verify_password


def _future_date(days: int = 14) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(days=days)
    ).strftime("%Y-%m-%d")


def test_lecturer_request_cancel_and_confirmation_flow(test_engine, monkeypatch):
    monkeypatch.setattr(bookings, "default_engine", test_engine)
    monkeypatch.setattr(
        bookings,
        "get_user",
        lambda user_id: {"id": user_id, "role": "lecturer"},
    )

    with Session(test_engine) as session:
        room = Room(name="UAT Workshop", capacity=30)
        lecturer = User(
            username="uat_lecturer",
            email="uat_lecturer@example.com",
            password=encrypt_password("uat-password"),
            role="lecturer",
        )
        session.add(room)
        session.add(lecturer)
        session.commit()
        session.refresh(room)
        session.refresh(lecturer)
        lecturer_id = lecturer.id
        room_id = room.id

    preferred_date = _future_date()
    submitted = bookings.request_booking(
        lecturer_id,
        room_id=room_id,
        course_code="UAT-100",
        headcount=20,
        preferred_date=preferred_date,
        start_time="09:00",
        end_time="10:00",
        resources="Projector",
    )

    assert submitted["ok"] is True
    assert submitted["booking"]["status"] == "pending"
    booking_id = submitted["booking"]["id"]
    assert bookings.get_confirmation(submitted["booking"]["confirmation_code"] or "missing")["ok"] is False

    cancelled = bookings.cancel_booking(lecturer_id, booking_id)

    assert cancelled["ok"] is True
    assert cancelled["booking"]["status"] == "cancelled"
    assert cancelled["booking"]["confirmation_code"] is None

    with Session(test_engine) as session:
        persisted = session.get(Booking, booking_id)
        assert persisted is not None
        assert persisted.status == "cancelled"
        assert persisted.confirmation_code is None
        stored_user = session.get(User, lecturer_id)
        assert stored_user is not None
        assert stored_user.password != "uat-password"
        assert verify_password("uat-password", stored_user.password)


def test_lecturer_validation_and_capacity_rejection(test_engine, monkeypatch):
    monkeypatch.setattr(bookings, "default_engine", test_engine)
    monkeypatch.setattr(
        bookings,
        "get_user",
        lambda user_id: {"id": user_id, "role": "lecturer"},
    )

    with Session(test_engine) as session:
        room = Room(name="UAT Small Room", capacity=12)
        lecturer = User(
            username="uat_validation",
            email="uat_validation@example.com",
            password=encrypt_password("uat-password"),
            role="lecturer",
        )
        session.add(room)
        session.add(lecturer)
        session.commit()
        session.refresh(room)
        session.refresh(lecturer)

    invalid = bookings.request_booking(
        lecturer.id,
        room_id=room.id,
        course_code="",
        headcount=10,
        preferred_date=_future_date(),
        start_time="09:00",
        end_time="10:00",
        resources="Projector",
    )
    assert invalid == {"ok": False, "error": "course code is required"}

    over_capacity = bookings.request_booking(
        lecturer.id,
        room_id=room.id,
        course_code="UAT-101",
        headcount=13,
        preferred_date=_future_date(),
        start_time="09:00",
        end_time="10:00",
        resources="Projector",
    )
    assert over_capacity["ok"] is False
    assert over_capacity["error"] in {
        "room capacity exceeded",
        "room capacity exceeded; 13 students exceeds effective capacity 12",
    }
