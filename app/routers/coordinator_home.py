
from collections.abc import Mapping
from typing import Any

from fastapi import Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.dependencies.auth import CoordinatorDep
from app.dependencies.csrf import CsrfTokenDep
from app.services import bookings
from app.utilities.flash import flash

from . import router, templates


def _format_booking_ids(booking_ids: list[int]) -> str:
    labels = [f"#{booking_id}" for booking_id in booking_ids]
    if len(labels) == 1:
        return f"Booking {labels[0]}"
    if len(labels) == 2:
        return f"Bookings {labels[0]} and {labels[1]}"
    return f"Bookings {', '.join(labels[:-1])}, and {labels[-1]}"


def _approval_feedback(
    booking_id: int,
    verdict: Mapping[str, Any],
    *,
    override_requested: bool = False,
) -> str:
    if verdict.get("override_used") is True:
        message = f"Booking #{booking_id} approved using the larger-cohort override."
    elif override_requested:
        message = f"Booking #{booking_id} approved; no override was needed."
    else:
        message = f"Booking #{booking_id} approved."

    reason = verdict.get("reason")
    if reason == "earlier request wins":
        message += " An earlier booking has priority for this time slot."
    elif reason == "slot free":
        message += " The time slot is available."
    elif reason and reason not in {
        "booking accepted",
        "larger cohort coordinator override",
    }:
        readable_reason = reason.replace("-", " ").replace("_", " ")
        message += f" {readable_reason[0].upper()}{readable_reason[1:].rstrip('.')}."

    displaced_ids = verdict.get("displace_ids") or []
    if displaced_ids:
        displaced_bookings = _format_booking_ids(displaced_ids)
        verb = "was" if len(displaced_ids) == 1 else "were"
        message += f" {displaced_bookings} {verb} displaced and rejected."

    return message


def _approval_error_message(error: str) -> str:
    if error == "earlier request wins":
        return "Approval unsuccessful. An earlier booking has priority for this time slot."
    return error


def coordinator_redirect(request: Request):
    return RedirectResponse(
        url=request.url_for("coordinator_home_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/coordinator", response_class=HTMLResponse, name="coordinator_home_view")
async def coordinator_home_view(request: Request, user: CoordinatorDep):
    booking_list = bookings.list_bookings()
    room_list = bookings.list_rooms()
    conflict_history = bookings.list_conflict_decisions()

    return templates.TemplateResponse(
        request=request,
        name="coordinator.html",
        context={
            "user": user,
            "bookings": booking_list,
            "rooms": room_list,
            "conflict_decisions": conflict_history,
        },
    )


@router.post("/coordinator/bookings/{booking_id}/approve")
async def approve_booking_action(
    request: Request,
    user: CoordinatorDep,
    csrf: CsrfTokenDep,
    booking_id: int,
):
    result = bookings.coordinator_override_accept(
        coordinator_id=user.id,
        booking_id=booking_id,
        coordinator_override=False,
    )

    if result["ok"]:
        verdict = result.get("verdict", {})
        flash(request, _approval_feedback(booking_id, verdict))
    else:
        flash(
            request,
            _approval_error_message(result.get("error", "Approval failed.")),
            "danger",
        )

    return coordinator_redirect(request)


@router.post("/coordinator/bookings/{booking_id}/reject")
async def reject_booking_action(
    request: Request,
    user: CoordinatorDep,
    csrf: CsrfTokenDep,
    booking_id: int,
):
    result = bookings.coordinator_reject(
        coordinator_id=user.id,
        booking_id=booking_id,
    )

    if result["ok"]:
        flash(request, f"Booking #{booking_id} rejected.")
    else:
        flash(request, result.get("error", "Rejection failed."), "danger")

    return coordinator_redirect(request)


@router.post("/coordinator/bookings/{booking_id}/override")
async def override_booking_action(
    request: Request,
    user: CoordinatorDep,
    csrf: CsrfTokenDep,
    booking_id: int,
    override_justification: str = Form(""),
):
    justification = override_justification.strip()

    if not justification:
        flash(
            request,
            "A justification is required for an override.",
            "danger",
        )
        return coordinator_redirect(request)

    result = bookings.coordinator_override_accept(
        coordinator_id=user.id,
        booking_id=booking_id,
        override_justification=justification,
        coordinator_override=True,
    )

    if result["ok"]:
        verdict = result.get("verdict", {})
        flash(
            request,
            _approval_feedback(
                booking_id,
                verdict,
                override_requested=True,
            ),
        )
    else:
        flash(
            request,
            _approval_error_message(
                result.get("error", "Override approval failed.")
            ),
            "danger",
        )

    return coordinator_redirect(request)


@router.post("/coordinator/bookings/{booking_id}/cancel")
async def cancel_booking_action(
    request: Request,
    user: CoordinatorDep,
    csrf: CsrfTokenDep,
    booking_id: int,
):
    result = bookings.cancel_booking(
        actor_id=user.id,
        booking_id=booking_id,
    )

    if result["ok"]:
        flash(request, f"Booking #{booking_id} cancelled successfully.")
    else:
        flash(request, result.get("error", "Cancellation failed."), "danger")

    return coordinator_redirect(request)
