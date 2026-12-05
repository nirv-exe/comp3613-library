import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.dependencies.auth import get_current_user
from app.main import app
from app.routers import templates
from app.services import bookings, rooms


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


@pytest.fixture
def admin_html_client():
    async def current_user():
        return SimpleNamespace(id=1, username="admin", role="admin")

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


def _stub_coordinator_dashboard(
    monkeypatch, booking_rows=None, room_rows=None, decisions=None
):
    monkeypatch.setattr(bookings, "list_bookings", lambda **kwargs: booking_rows or [])
    monkeypatch.setattr(bookings, "list_rooms", lambda: room_rows or [])
    monkeypatch.setattr(
        bookings,
        "list_conflict_decisions",
        lambda: decisions or [],
    )


def test_admin_room_cards_preserve_capacity_modes_forms_and_restore_confirmation(
    admin_html_client, monkeypatch
):
    monkeypatch.setattr(
        rooms,
        "list_rooms",
        lambda: [
            {
                "id": 1,
                "name": "Default room",
                "capacity": None,
                "effective_capacity": 30,
            },
            {
                "id": 2,
                "name": "Custom room",
                "capacity": 30,
                "effective_capacity": 30,
            },
            {
                "id": 3,
                "name": "Large room",
                "capacity": 45,
                "effective_capacity": 45,
            },
        ],
    )

    response = admin_html_client.get("/admin")

    assert response.status_code == 200
    assert response.text.count('class="card dashboard-card room-config-card mb-3"') == 3
    assert 'href="http://testserver/coordinator"' in response.text

    default_card = re.search(
        r'<section class="card dashboard-card room-config-card mb-3" '
        r'aria-labelledby="room-heading-1">(.*?)</section>',
        response.text,
        re.DOTALL,
    )
    custom_card = re.search(
        r'<section class="card dashboard-card room-config-card mb-3" '
        r'aria-labelledby="room-heading-2">(.*?)</section>',
        response.text,
        re.DOTALL,
    )
    assert default_card is not None
    assert custom_card is not None
    assert 'capacity-mode--default' in default_card.group(1)
    assert "Default capacity" in default_card.group(1)
    assert 'capacity-mode--custom' in custom_card.group(1)
    assert "Custom capacity" in custom_card.group(1)
    assert 'data-effective-capacity="30"' in custom_card.group(1)

    default_restore = re.search(
        r'<button[^>]*data-restore-capacity-trigger[^>]*>',
        default_card.group(1),
    )
    custom_restore = re.search(
        r'<button[^>]*data-restore-capacity-trigger[^>]*>',
        custom_card.group(1),
    )
    assert default_restore is not None and "disabled" in default_restore.group(0)
    assert custom_restore is not None and "disabled" not in custom_restore.group(0)

    update_form = re.search(
        r'<form id="room-update-form-2"[^>]*>(.*?)</form>',
        custom_card.group(1),
        re.DOTALL,
    )
    reset_form = re.search(
        r'<form method="post"\s+action="http://testserver/admin/rooms/2/reset-capacity"'
        r'[^>]*>(.*?)</form>',
        custom_card.group(1),
        re.DOTALL,
    )
    assert update_form is not None
    assert reset_form is not None
    assert 'action="http://testserver/admin/rooms/2/update"' in custom_card.group(1)
    assert 'name="csrf_token" value="' in update_form.group(1)
    assert 'name="name"' in update_form.group(1)
    assert 'name="capacity"' in update_form.group(1)
    assert 'name="csrf_token" value="' in reset_form.group(1)
    assert 'form="room-update-form-2"' in custom_card.group(1)

    assert 'id="restore-capacity-modal"' in response.text
    main_end = response.text.index("</main>")
    restore_modal_start = response.text.index('id="restore-capacity-modal"')
    cancel_modal_start = response.text.index('id="cancel-booking-modal"')
    assert main_end < restore_modal_start < cancel_modal_start
    assert "Keep current capacity" in response.text
    assert "Restore default capacity" in response.text
    assert 'class="modal-dialog modal-dialog-centered modal-dialog-scrollable"' in response.text
    assert 'class="btn-close" data-bs-dismiss="modal" aria-label="Close"' in response.text
    assert re.search(
        r'<button type="button"\s+class="btn btn-outline-secondary"\s+'
        r'data-bs-dismiss="modal">',
        response.text,
    )
    assert (
        '<button type="button" class="btn btn-primary" '
        'id="confirm-capacity-restoration">'
    ) in response.text
    assert 'aria-labelledby="restore-capacity-modal-title"' in response.text
    assert 'aria-describedby="restore-capacity-modal-message"' in response.text
    assert 'currentCapacity.textContent = `${activeTrigger.dataset.effectiveCapacity} students`' in response.text
    assert 'defaultCapacity.textContent = `${activeTrigger.dataset.defaultCapacity} students`' in response.text
    assert 'form.dataset.submissionStarted === "true"' in response.text
    assert "requestSubmit(activeTrigger)" in response.text
    assert 'hidden.bs.modal' in response.text
    assert 'activeTrigger.focus()' in response.text


def test_admin_duplicate_room_name_error_uses_admin_wording_in_shared_toast(
    admin_html_client, monkeypatch
):
    monkeypatch.setattr(rooms, "list_rooms", lambda: [])
    messages = [
        {"type": "danger", "message": "room name already exists"},
        {"type": "danger", "message": "another admin error"},
    ]
    monkeypatch.setitem(
        templates.env.globals,
        "get_flashed_messages",
        lambda request: messages,
    )

    response = admin_html_client.get("/admin")

    assert response.status_code == 200
    html = " ".join(response.text.split())
    assert (
        'data-toast-type="error" data-toast-persistent="true" hidden>'
        "room name already exists"
    ) in html
    assert 'const backendMessage = "room name already exists"' in response.text
    assert "toastMessage.textContent === backendMessage" in response.text
    assert 'const displayMessage = "A room with this name already exists."' in response.text
    assert "new MutationObserver" in response.text
    assert "toastMessage.textContent = displayMessage" in response.text
    assert (
        'data-toast-type="error" data-toast-persistent="true" hidden>'
        "another admin error"
    ) in html


def test_login_password_toggle_preserves_login_form_and_is_accessible():
    with TestClient(app) as client:
        response = client.get("/login")

    assert response.status_code == 200
    assert re.search(r'<form method="POST" action="[^"]*/login">', response.text)
    assert 'name="csrf_token" value="' in response.text
    assert (
        '<input class="form-control" type="text" id="username" '
        'name="username" required autofocus>'
    ) in response.text
    assert (
        '<input class="form-control" type="password" id="password" '
        'name="password" required>'
    ) in response.text
    assert 'type="button"' in response.text
    assert 'aria-label="Show password"' in response.text
    assert 'aria-label", visible ? "Hide password" : "Show password"' in response.text
    assert 'aria-controls="password"' in response.text
    assert 'aria-pressed="false"' in response.text
    assert 'password.type = visible ? "text" : "password"' in response.text
    assert 'eyeOff.hidden = !visible' in response.text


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
    assert "window.showConfirmationToast(" in response.text
    assert response.text.count('id="confirmation-toast"') == 1
    assert "Return to your signed-in confirmation view" not in response.text
    assert "Back to my bookings" in response.text
    assert ".confirmation-share-controls {" in styles.text
    assert "gap: 1rem;" in styles.text
    assert ".confirmation-toast {" in styles.text
    assert ".confirmation-toast.is-visible {" in styles.text
    assert "position: fixed;" in styles.text
    assert "left: 50%;" in styles.text
    assert "bottom: max(1rem, env(safe-area-inset-bottom));" in styles.text
    assert "transform: translate(-50%, 0.75rem);" in styles.text
    assert "aria-atomic=\"true\"" in response.text
    assert ".confirmation-toast--error {" in styles.text
    assert ".confirmation-toast--warning {" in styles.text
    assert "max-height: min(60vh, 24rem);" in styles.text
    assert "transition: none;" in styles.text


def test_authenticated_success_flashes_use_shared_toasts_and_preserve_feedback(
    coordinator_html_client, monkeypatch
):
    messages = [
        {"type": "success", "message": "Room update saved & verified."},
        {"type": "danger", "message": "Rejection failed; retry after review."},
        {"type": "warning", "message": "A booking needs manual review."},
        {
            "type": "success",
            "message": "Booking #13 approved using the larger-cohort override.",
        },
        {
            "type": "success",
            "message": "Booking #13 approved using the larger-cohort override. Booking #12 was displaced and rejected.",
        },
        {"type": "danger", "message": "A justification is required for an override."},
    ]
    monkeypatch.setitem(
        templates.env.globals,
        "get_flashed_messages",
        lambda request: messages,
    )

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    html = " ".join(response.text.split())
    assert (
        'data-toast-type="success" data-toast-persistent="false" hidden>'
        "Room update saved &amp; verified.</div>"
    ) in html
    assert (
        'data-toast-type="error" data-toast-persistent="true" hidden>'
        "Rejection failed; retry after review.</div>"
    ) in html
    assert (
        'data-toast-type="warning" data-toast-persistent="true" hidden>'
        "A booking needs manual review.</div>"
    ) in html
    assert (
        '<div class="alert alert-danger feedback-message" role="alert">'
        "A justification is required for an override.</div>"
    ) in html
    assert (
        'data-toast-type="success" data-toast-persistent="false" hidden>'
        "Booking #13 approved using the larger-cohort override.</div>"
    ) in html
    assert (
        'data-toast-type="success" data-toast-persistent="true" hidden>'
        "Booking #13 approved using the larger-cohort override. "
        "Booking #12 was displaced and rejected.</div>"
    ) in html
    assert "confirmationToastQueue.shift()" in html
    assert "source.textContent" in html
    assert "confirmationToastQueue.splice(insertIndex, 0, notification)" in html
    assert "setTimeout(hideConfirmationToast, 3000)" in html
    assert '"confirmation-toast--warning"' in html
    assert '"confirmation-toast--persistent"' in html
    assert "source.remove()" in html
    assert "<noscript>" in html


def test_coordinator_summary_history_labels_and_timestamps(
    coordinator_html_client, monkeypatch
):
    statuses = ["pending", "accepted", "rejected", "cancelled", "pending"]
    booking_rows = [
        {
            "id": index,
            "room_id": 1,
            "course_code": "COMP3613",
            "preferred_date": "2026-12-04",
            "start_time": "09:00",
            "end_time": "10:00",
            "headcount": 24,
            "created_at": (
                "2026-12-04T18:33:31+00:00"
                if index == 1
                else "not-a-timestamp"
                if index == 2
                else None
            ),
            "status": booking_status,
            "resources": "A long resource description " * 12,
        }
        for index, booking_status in enumerate(statuses, start=1)
    ]
    decisions = [
        {
            "booking_id": 1,
            "stage": "submission",
            "decision": "accept",
            "reason": "slot free",
            "policy": "earlier-request-wins",
            "booking_status": "pending",
            "override_used": False,
            "override_justification": None,
            "created_at": "2026-12-04T18:33:31+00:00",
        },
        {
            "booking_id": None,
            "stage": "submission",
            "decision": "reject",
            "reason": "earlier request wins",
            "policy": "earlier-request-wins",
            "booking_status": "rejected",
            "override_used": False,
            "override_justification": None,
            "created_at": "2026-12-04T18:34:31+00:00",
        },
        {
            "booking_id": 2,
            "stage": "submission",
            "decision": "reject",
            "reason": "earlier request wins",
            "policy": "earlier-request-wins",
            "booking_status": "pending",
            "override_used": False,
            "override_justification": None,
            "created_at": "2026-12-04T18:35:31+00:00",
        },
        {
            "booking_id": 2,
            "stage": "approval",
            "decision": "accept",
            "reason": "larger cohort coordinator override",
            "policy": "larger-cohort-override",
            "booking_status": "accepted",
            "override_used": True,
            "override_justification": "Reviewed after conflicts were checked.",
            "created_at": "2026-12-04T18:36:31+00:00",
        },
        {
            "booking_id": 3,
            "stage": "approval",
            "decision": "reject",
            "reason": "earlier request wins",
            "policy": "earlier-request-wins",
            "booking_status": "pending",
            "override_used": False,
            "override_justification": None,
            "created_at": "2026-12-04T18:37:31+00:00",
        },
        {
            "booking_id": 4,
            "stage": "displacement",
            "decision": "reject",
            "reason": "larger cohort coordinator override",
            "policy": "larger-cohort-override",
            "booking_status": "rejected",
            "override_used": True,
            "override_justification": "Reviewed after conflicts were checked.",
            "created_at": "2026-12-04T18:38:31+00:00",
        },
        {
            "booking_id": 5,
            "stage": "manual-rejection",
            "decision": "reject",
            "reason": "manual rejection",
            "policy": "manual-rejection",
            "booking_status": "rejected",
            "override_used": False,
            "override_justification": None,
            "created_at": "2026-12-04T18:39:31+00:00",
        },
        {
            "booking_id": 6,
            "stage": "policy-check",
            "decision": "review-required",
            "reason": "unrecognized reason",
            "policy": "custom_policy",
            "booking_status": None,
            "override_used": False,
            "override_justification": "A " * 200,
            "created_at": "2026-12-04T18:40:31+00:00",
        },
    ]
    _stub_coordinator_dashboard(
        monkeypatch,
        booking_rows,
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
        decisions,
    )

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    history_table = re.search(
        r'<table class="table app-table coordinator-table coordinator-decision-history">'
        r"(.*?)</table>",
        response.text,
        re.DOTALL,
    )
    assert history_table is not None
    for column in (
        "Booking",
        "Stage",
        "Evaluation outcome",
        "Reason",
        "Policy",
        "Booking status at decision",
        "Override",
        "Justification",
        "Recorded at",
    ):
        assert re.search(
            rf"<th scope=\"col\">\s*{re.escape(column)}\s*</th>",
            history_table.group(1),
        )
    for status_name in ("total", "pending", "accepted", "rejected", "cancelled"):
        assert f"coordinator-stat--{status_name}" in response.text
    cancelled_card = re.search(
        r'<article class="coordinator-stat coordinator-stat--cancelled">(.*?)</article>',
        response.text,
        re.DOTALL,
    )
    assert cancelled_card is not None
    assert "<strong>1</strong>" in cancelled_card.group(1)
    assert "Cancelled bookings" in cancelled_card.group(1)
    assert "5 records" in response.text
    assert "Booking decision history" in response.text
    assert (
        "Review booking submissions, approval decisions, conflict outcomes "
        "and override justifications."
    ) in response.text
    assert "Evaluation outcome" in response.text
    assert "Booking status at decision" in response.text
    for outcome in (
        "Request validated",
        "Conflict detected",
        "Approved",
        "Approval denied",
        "Displaced",
        "Rejected",
    ):
        assert outcome in response.text
    for readable_value in (
        "Slot available",
        "Earlier request has priority",
        "First Come, First Served (FCFS)",
        "Larger-cohort override",
        "Authorised larger-cohort override",
        "Policy Check",
        "Review Required",
        "Custom Policy",
        "Unrecognized Reason",
    ):
        assert readable_value in response.text
    assert "datetime=\"2026-12-04T18:33:31+00:00\"" in response.text
    assert 'datetime="not-a-timestamp"' in response.text
    assert "America/Port_of_Spain" in response.text
    assert "(AST)" in response.text
    assert "Number.isNaN(parsedTimestamp.getTime())" in response.text
    assert "Intl.DateTimeFormat" in response.text
    assert "created_at" not in response.text
    assert "data-coordinator-timestamp" in response.text


def test_coordinator_record_and_decision_counts_use_singular_forms(
    coordinator_html_client, monkeypatch
):
    _stub_coordinator_dashboard(
        monkeypatch,
        [
            {
                "id": 1,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2026-12-04T18:33:31+00:00",
                "status": "pending",
                "resources": "Projector",
            }
        ],
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
        [
            {
                "booking_id": 1,
                "stage": "submission",
                "decision": "accept",
                "reason": "slot free",
                "policy": "earlier-request-wins",
                "booking_status": "pending",
                "override_used": False,
                "override_justification": None,
                "created_at": "2026-12-04T18:33:31+00:00",
            }
        ],
    )

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    assert re.search(r">\s*1 record\s*</span>", response.text)
    assert re.search(r">\s*1 entry\s*</span>", response.text)


def test_coordinator_cancel_modal_keeps_original_form_and_csrf(
    coordinator_html_client, monkeypatch
):
    _stub_coordinator_dashboard(
        monkeypatch,
        [
            {
                "id": 17,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2026-12-04T18:33:31+00:00",
                "status": "accepted",
                "resources": "Projector",
            }
        ],
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    assert (
        'action="http://testserver/coordinator/bookings/17/cancel"'
        in response.text
    )
    assert 'data-course-code="COMP3613"' in response.text
    assert 'data-room-name="Workshop A"' in response.text
    assert 'data-booking-date="2026-12-04"' in response.text
    assert 'data-start-time="09:00"' in response.text
    assert 'data-end-time="10:00"' in response.text
    assert 'data-headcount="24"' in response.text
    assert 'data-booking-status="accepted"' in response.text
    assert 'name="csrf_token" value="' in response.text
    assert 'id="cancel-booking-modal"' in response.text
    assert "Cancel booking?" in response.text
    assert "Keep booking" in response.text
    assert (
        "Cancelling this booking will release the room slot and invalidate its confirmation link."
        in response.text
    )
    assert "requestSubmit()" in response.text
    assert "hidden.bs.modal" in response.text
    assert "focus()" in response.text
    assert "bootstrap.Modal.getOrCreateInstance" in response.text
    assert 'data-bs-dismiss="modal"' in response.text
    assert "reportValidity()" in response.text
    assert "return confirm('Are you sure you want to cancel this workshop booking?');" in response.text


def test_coordinator_reject_modal_uses_original_form_and_csrf(
    coordinator_html_client, monkeypatch
):
    _stub_coordinator_dashboard(
        monkeypatch,
        [
            {
                "id": 29,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2026-12-04T18:33:31+00:00",
                "status": "pending",
                "resources": "Projector",
            }
        ],
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )

    response = coordinator_html_client.get("/coordinator")

    assert response.status_code == 200
    reject_form = re.search(
        r'<form method="post"\s+action="http://testserver/coordinator/bookings/29/reject"[^>]*>'
        r"(.*?)</form>",
        response.text,
        re.DOTALL,
    )
    assert reject_form is not None
    reject_form_html = reject_form.group(0)
    assert 'name="csrf_token" value="' in reject_form_html
    assert 'type="submit"' in reject_form_html
    assert 'data-reject-modal-trigger' in reject_form_html
    assert 'data-course-code="COMP3613"' in reject_form_html
    assert 'data-room-name="Workshop A"' in reject_form_html
    assert 'data-booking-date="2026-12-04"' in reject_form_html
    assert 'data-start-time="09:00"' in reject_form_html
    assert 'data-end-time="10:00"' in reject_form_html
    assert 'data-headcount="24"' in reject_form_html
    assert 'data-cancel-modal-trigger' not in reject_form_html
    assert (
        "onsubmit=\"if (this.dataset.modalConfirmed === 'true') "
        "{ this.dataset.modalConfirmed = 'false'; return true; } "
        "return confirm('Are you sure you want to reject this booking?');\""
    ) in reject_form_html
    assert 'id="cancel-booking-modal"' in response.text
    assert 'data-bs-dismiss="modal"' in response.text
    assert 'aria-labelledby="cancel-booking-modal-title"' in response.text
    assert 'modalTitle.textContent = rejecting ? "Reject booking?"' in response.text
    assert 'keepButton.textContent = rejecting ? "Keep request"' in response.text
    assert 'confirmButton.textContent = rejecting ? "Reject booking"' in response.text
    assert (
        "Rejecting this request will mark it as rejected, remove it from pending review, "
        "and record the decision in booking history."
    ) in response.text
    assert 'querySelectorAll(' in response.text
    assert '"[data-cancel-modal-trigger], [data-reject-modal-trigger]"' in response.text
    assert "event.preventDefault()" in response.text
    assert "form.dataset.submissionStarted === \"true\"" in response.text
    assert 'form.dataset.modalConfirmed = "true"' in response.text
    assert "form.requestSubmit()" in response.text


def test_lecturer_cancel_modal_shows_pending_booking_details(
    lecturer_html_client, monkeypatch
):
    booking = {
        "id": 23,
        "lecturer_id": 1,
        "room_id": 1,
        "course_code": "COMP3613",
        "preferred_date": "2026-12-05",
        "start_time": "10:00",
        "end_time": "11:00",
        "headcount": 18,
        "created_at": "2026-12-04T18:33:31+00:00",
        "status": "pending",
        "resources": "Whiteboard",
    }
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 1, "name": "Workshop B", "effective_capacity": 30}],
    )
    monkeypatch.setattr(bookings, "list_bookings", lambda **kwargs: [booking])

    response = lecturer_html_client.get("/lecturer")

    assert response.status_code == 200
    assert (
        'action="http://testserver/lecturer/bookings/23/cancel"'
        in response.text
    )
    assert 'data-room-name="Workshop B"' in response.text
    assert 'data-booking-status="pending"' in response.text
    assert (
        "Cancelling this pending request will remove it from coordinator review."
        in response.text
    )
    assert 'name="csrf_token" value="' in response.text


def test_coordinator_layout_styles_are_responsive_and_keep_horizontal_table_scroll(
    coordinator_html_client, monkeypatch
):
    _stub_coordinator_dashboard(monkeypatch)
    response = coordinator_html_client.get("/coordinator")
    styles = coordinator_html_client.get("/static/css/app.css")

    assert response.status_code == 200
    assert styles.status_code == 200
    assert "grid-template-columns: repeat(5, minmax(0, 1fr));" in styles.text
    assert "grid-template-columns: repeat(3, minmax(0, 1fr));" in styles.text
    assert ".coordinator-stat--cancelled {" in styles.text
    assert "min-height: 150px;" in styles.text
    assert "grid-template-columns: 1fr 1fr;" in styles.text
    assert "overflow-x: auto;" in styles.text
    assert "max-height: none;" in styles.text
    assert ".table-scroll-hint[hidden]" in styles.text
    assert 'hint.textContent = "Scroll horizontally to view more"' in response.text
    assert "container.scrollWidth <= container.clientWidth + 1" in response.text
    assert "new ResizeObserver(updateOverflowHint)" in response.text
    assert "new MutationObserver(updateOverflowHint)" in response.text
    history_panel = re.search(
        r'<section class="coordinator-panel coordinator-history">(.*?)</section>',
        response.text,
        re.DOTALL,
    )
    assert history_panel is not None
    assert 'class="table-responsive coordinator-table-wrap"' not in history_panel.group(1)
    assert 'class="coordinator-empty"' in history_panel.group(1)
    assert re.search(
        r"<strong>No booking decisions recorded</strong>\s*"
        r"<span>Decision records will appear here as bookings are processed.</span>",
        history_panel.group(1),
    )
    assert "white-space: nowrap;" in styles.text
    assert "overflow-wrap: anywhere;" in styles.text
    assert ".coordinator-decision-history td:nth-child(4)" in styles.text
    assert ".coordinator-decision-history .coordinator-policy" in styles.text
    assert ".coordinator-decision-history td:nth-child(8)" in styles.text
    assert "No booking decisions recorded" in response.text
    assert ".coordinator-actions {" in styles.text
    assert "gap: 0.45rem;" in styles.text
    assert "overflow-wrap: anywhere;" in styles.text
    assert ".app-cancel-confirm {" in styles.text
    assert "grid-template-columns: 1fr;" in styles.text
    base_modal_layout = styles.text.index(".app-cancel-booking-details {")
    mobile_breakpoint = styles.text.rfind("@media (max-width: 600px)")
    mobile_modal_layout = styles.text.index(
        ".app-cancel-booking-details {", mobile_breakpoint
    )
    assert base_modal_layout < mobile_breakpoint < mobile_modal_layout
    assert "Showing ${recordCountLabel(visibleCount)} of" in response.text
    assert "recordCountDisplay.textContent" in response.text
    assert 'id="coordinator-record-count"' in response.text


def test_lecturer_booking_table_keeps_date_and_time_readable(
    lecturer_html_client, monkeypatch
):
    booking = {
        "id": 41,
        "lecturer_id": 1,
        "room_id": 2,
        "course_code": "COMP3613",
        "preferred_date": "2026-12-05",
        "start_time": "09:00",
        "end_time": "10:30",
        "headcount": 24,
        "status": "pending",
        "resources": "Projector",
    }
    monkeypatch.setattr(
        bookings,
        "list_rooms",
        lambda: [{"id": 2, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(bookings, "list_bookings", lambda **kwargs: [booking])

    response = lecturer_html_client.get("/lecturer")
    styles = lecturer_html_client.get("/static/css/app.css")

    assert response.status_code == 200
    assert styles.status_code == 200
    assert 'class="table app-table lecturer-bookings-table"' in response.text
    assert '<span class="booking-date">2026-12-05</span>' in response.text
    assert '<span class="booking-time">09:00–10:30</span>' in response.text
    assert ".lecturer-bookings-table {" in styles.text
    assert ".booking-datetime .booking-date" in styles.text
    mobile_breakpoint = styles.text.rfind("@media (max-width: 600px)")
    mobile_booking_table = styles.text.index(
        ".lecturer-bookings-table {", mobile_breakpoint
    )
    mobile_booking_rules = styles.text[mobile_booking_table:]
    assert mobile_breakpoint < mobile_booking_table
    assert "min-width:" in mobile_booking_rules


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
        (True, "approved using the larger-cohort override"),
        (False, "approved; no override was needed"),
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


@pytest.mark.parametrize(
    ("displaced_ids", "expected_displacement"),
    [
        ([2], "Booking #2 was displaced and rejected."),
        ([2, 4, 7], "Bookings #2, #4, and #7 were displaced and rejected."),
    ],
)
def test_override_feedback_names_displaced_booking_ids(
    coordinator_html_client, monkeypatch, displaced_ids, expected_displacement
):
    _stub_coordinator_dashboard(
        monkeypatch,
        [
            {
                "id": 3,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2026-12-04T18:33:31+00:00",
                "status": "pending",
                "resources": "Projector",
            }
        ],
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(
        bookings,
        "coordinator_override_accept",
        lambda **kwargs: {
            "ok": True,
            "verdict": {
                "override_used": True,
                "reason": "larger cohort coordinator override",
                "displace_ids": displaced_ids,
            },
        },
    )
    token = _csrf_token(coordinator_html_client.get("/coordinator"))

    response = coordinator_html_client.post(
        "/coordinator/bookings/3/override",
        data={"csrf_token": token, "override_justification": "Reviewed"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    html = " ".join(response.text.split())
    assert (
        'data-toast-type="success" data-toast-persistent="true" hidden>'
        f'Booking #3 approved using the larger-cohort override. {expected_displacement}</div>'
    ) in html
    assert 'data-toast-persistent="true"' in html


def test_failed_fcfs_approval_uses_clear_feedback(
    coordinator_html_client, monkeypatch
):
    _stub_coordinator_dashboard(
        monkeypatch,
        [
            {
                "id": 12,
                "room_id": 1,
                "course_code": "COMP3613",
                "preferred_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "10:00",
                "headcount": 24,
                "created_at": "2026-12-04T18:33:31+00:00",
                "status": "pending",
                "resources": "Projector",
            }
        ],
        [{"id": 1, "name": "Workshop A", "effective_capacity": 30}],
    )
    monkeypatch.setattr(
        bookings,
        "coordinator_override_accept",
        lambda **kwargs: {
            "ok": False,
            "error": "earlier request wins",
            "verdict": {"reason": "earlier request wins"},
        },
    )
    token = _csrf_token(coordinator_html_client.get("/coordinator"))

    response = coordinator_html_client.post(
        "/coordinator/bookings/12/approve",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    assert response.status_code == 200
    html = " ".join(response.text.split())
    assert (
        'data-toast-type="error" data-toast-persistent="true" hidden>'
        'Approval unsuccessful. An earlier booking has priority for this time slot.</div>'
    ) in html
