import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.dependencies.auth import get_current_user
from app.main import app
from app.services import bookings


@pytest.fixture
def coordinator_html_client():
    async def current_user():
        return SimpleNamespace(id=7, username="coordinator", role="coordinator")

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_current_user] = current_user
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


@pytest.fixture
def lecturer_html_client():
    async def current_user():
        return SimpleNamespace(id=1, username="lecturer", role="lecturer")

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_current_user] = current_user
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def _csrf_token(response):
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    assert match is not None
    return match.group(1)


def test_public_confirmation_shows_only_workshop_details(monkeypatch):
    monkeypatch.setattr(
        bookings,
        "get_confirmation",
        lambda code: {
            "ok": True,
            "booking": {
                "confirmation_code": code,
                "course_code": "COMP3613",
                "lecturer_id": 456,
                "room_id": 1,
                "preferred_date": "2099-03-15",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "resources": "Private workshop supply notes",
                "status": "accepted",
                "override_used": 0,
            },
        },
    )
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop A"}],
    )

    with TestClient(app) as client:
        response = client.get("/confirmations/CONF-PUBLIC")

    assert response.status_code == 200
    assert "COMP3613" in response.text
    assert "Workshop A" in response.text
    assert "2099-03-15" in response.text
    assert "09:00" in response.text
    assert "10:00" in response.text
    assert "Headcount" not in response.text
    assert "Private workshop supply notes" not in response.text
    assert "headcount" not in response.text
    assert "resources" not in response.text
    assert "lecturer_id" not in response.text
    assert "456" not in response.text
    assert "override_used" not in response.text


@pytest.mark.parametrize("confirmation_code", ["CONF-INVALID", "CONF-CANCELLED", "CONF-REJECTED"])
def test_unavailable_confirmations_are_not_public(monkeypatch, confirmation_code):
    monkeypatch.setattr(
        bookings,
        "get_confirmation",
        lambda code: {"ok": False, "error": "not found"},
    )

    with TestClient(app) as client:
        response = client.get(f"/confirmations/{confirmation_code}")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")
    assert "Confirmation unavailable" in response.text
    assert (
        "This confirmation link is invalid or the workshop booking is no longer accepted."
        in response.text
    )
    assert "Return to homepage" in response.text
    assert "application/json" not in response.headers["content-type"]


def test_authenticated_confirmation_keeps_private_details_and_copy_link(
    lecturer_html_client, monkeypatch
):
    monkeypatch.setattr(
        bookings,
        "get_confirmation",
        lambda code: {
            "ok": True,
            "booking": {
                "confirmation_code": code,
                "course_code": "COMP3613",
                "lecturer_id": 1,
                "room_id": 1,
                "preferred_date": "2099-03-15",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "resources": "Projector and whiteboard",
                "status": "accepted",
            },
        },
    )
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop A"}],
    )

    response = lecturer_html_client.get("/lecturer/confirmations/CONF-PRIVATE")
    styles = lecturer_html_client.get("/static/css/app.css")

    assert response.status_code == 200
    assert styles.status_code == 200
    assert "24" in response.text
    assert "Projector and whiteboard" in response.text
    assert "http://testserver/confirmations/CONF-PRIVATE" in response.text
    assert 'id="copy-confirmation-link"' in response.text
    assert 'id="confirmation-toast"' in response.text
    assert "Confirmation link copied." in response.text
    assert "Unable to copy link. Please copy it manually." in response.text
    assert 'id="confirmation-toast-dismiss"' in response.text
    assert "navigator.clipboard.writeText(publicUrl)" in response.text
    assert "window.setTimeout(hideConfirmationToast, 3000)" in response.text
    assert "Return to your signed-in confirmation view" not in response.text
    assert "Back to my bookings" in response.text
    assert ".confirmation-share-controls {" in styles.text
    assert "gap: 1rem;" in styles.text
    assert ".confirmation-toast {" in styles.text
    assert ".confirmation-toast.is-visible {" in styles.text
    assert "position: fixed;" in styles.text
    assert "transition: none;" in styles.text


def test_lecturer_confirmation_still_checks_booking_ownership(
    lecturer_html_client, monkeypatch
):
    monkeypatch.setattr(
        bookings,
        "get_confirmation",
        lambda code: {
            "ok": True,
            "booking": {"lecturer_id": 2},
        },
    )

    response = lecturer_html_client.get("/lecturer/confirmations/CONF-OTHER")

    assert response.status_code == 404


def test_authenticated_skip_link_is_hidden_until_focus(
    coordinator_html_client,
):
    response = coordinator_html_client.get("/coordinator")
    styles = coordinator_html_client.get("/static/css/app.css")

    assert response.status_code == 200
    assert '<a class="app-skip-link" href="#main-content">' in response.text
    assert styles.status_code == 200
    assert ".app-skip-link:not(:focus-visible)" in styles.text
    assert ".app-skip-link:focus {" not in styles.text
    assert ".app-skip-link:focus-visible" in styles.text


def test_lecturer_sections_have_extra_vertical_spacing(
    lecturer_html_client, monkeypatch
):
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(bookings, "list_bookings", lambda **kwargs: [])

    response = lecturer_html_client.get("/lecturer")
    styles = lecturer_html_client.get("/static/css/app.css")

    assert response.status_code == 200
    assert 'class="dashboard-section lecturer-dashboard-section lecturer-room-section"' in response.text
    assert (
        'class="dashboard-section lecturer-dashboard-section lecturer-availability-section"'
        in response.text
    )
    assert ".lecturer-dashboard-section + .lecturer-dashboard-section" in styles.text
    assert "padding-top: 2rem;" in styles.text
    assert "gap: 1rem;" in styles.text


def test_coordinator_booking_displays_stored_resources(
    coordinator_html_client, monkeypatch
):
    monkeypatch.setattr(
        bookings,
        "list_bookings",
        lambda: [
            {
                "id": 12,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2099-03-15",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2099-01-01",
                "status": "pending",
                "resources": "Projector and whiteboard",
            }
        ],
    )
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(bookings, "list_conflict_decisions", lambda: [])

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    assert "Workshop resources" in response.text
    assert "Projector and whiteboard" in response.text


@pytest.mark.parametrize(
    ("override_used", "expected_message"),
    [
        (True, "approved using coordinator override"),
        (False, "approved; no override was used"),
    ],
)
def test_override_feedback_uses_backend_verdict(
    coordinator_html_client, monkeypatch, override_used, expected_message
):
    monkeypatch.setattr(
        bookings,
        "list_bookings",
        lambda: [
            {
                "id": 12,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2099-03-15",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2099-01-01",
                "status": "pending",
                "resources": "Projector",
            }
        ],
    )
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(bookings, "list_conflict_decisions", lambda: [])
    monkeypatch.setattr(
        bookings,
        "coordinator_override_accept",
        lambda **kwargs: {
            "ok": True,
            "verdict": {
                "override_used": override_used,
                "reason": "booking accepted",
                "displace_ids": [],
            },
        },
    )
    token = _csrf_token(coordinator_html_client.get("/coordinator"))

    response = coordinator_html_client.post(
        "/coordinator/bookings/12/override",
        data={"csrf_token": token, "override_justification": "Reviewed"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert expected_message in response.text
