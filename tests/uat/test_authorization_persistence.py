from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from app.models.booking import Booking
from app.models.room import Room
from app.models.user import User
from app.repositories.user import UserRepository
from app.services import bookings
from app.services.auth_service import AuthService
from app.utilities.security import verify_password


def test_login_authorization_confirmation_and_persistence(test_engine, monkeypatch):
    monkeypatch.setattr(bookings, "default_engine", test_engine)
    monkeypatch.setattr(
        bookings,
        "get_user",
        lambda user_id: {
            "id": user_id,
            "role": "lecturer",
        },
    )

    with Session(test_engine) as session:
        owner = User(
            id=9101,
            username="uat_owner",
            email="uat_owner@example.com",
            password="",
            role="lecturer",
        )
        other = User(
            id=9102,
            username="uat_other",
            email="uat_other@example.com",
            password="",
            role="lecturer",
        )
        room = Room(name="UAT Authorization Room", capacity=30)
        session.add_all([owner, other, room])
        session.commit()
        owner_id = owner.id
        other_id = other.id
        room_id = room.id

    with Session(test_engine) as session:
        auth = AuthService(UserRepository(session))
        created = auth.register_user(
            "uat_login",
            "uat_login@example.com",
            "uat-password",
        )
        token = auth.authenticate_user("uat_login", "uat-password")
        stored = UserRepository(session).get_by_username("uat_login")

        assert created is not None
        assert token
        assert stored is not None
        assert stored.password != "uat-password"
        assert verify_password("uat-password", stored.password)

    with Session(test_engine) as session:
        preferred_date = (
            datetime.now(timezone.utc) + timedelta(days=28)
        ).strftime("%Y-%m-%d")
        booking = Booking(
            lecturer_id=owner_id,
            room_id=room_id,
            course_code="UAT-AUTH",
            headcount=10,
            preferred_date=preferred_date,
            start_time="15:00",
            end_time="16:00",
            resources="Laptop",
            status="accepted",
            confirmation_code="CONF-UAT-AUTH",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        session.add(booking)
        session.commit()
        session.refresh(booking)
        booking_id = booking.id

    unauthorized = bookings.cancel_booking(other_id, booking_id)
    assert unauthorized == {"ok": False, "error": "forbidden"}

    valid_confirmation = bookings.get_confirmation("CONF-UAT-AUTH")
    assert valid_confirmation["ok"] is True

    with Session(test_engine) as session:
        accepted = session.get(Booking, booking_id)
        assert accepted is not None
        accepted.status = "rejected"
        accepted.confirmation_code = None
        session.add(accepted)
        session.commit()

    invalid_confirmation = bookings.get_confirmation("CONF-UAT-AUTH")
    assert invalid_confirmation == {"ok": False, "error": "not found"}
