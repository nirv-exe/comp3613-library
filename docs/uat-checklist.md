# Task #38 — UAT Checklist

## Pre-UAT Environment

- [ ] Application started against a known database
- [ ] Demo or test accounts created for lecturer, coordinator, and admin roles
- [ ] Test rooms include one configurable 30-person capacity and one overridden capacity
- [ ] Test dates do not overlap unrelated deployment data

## Lecturer Login

- [ ] Lecturer can log in with valid credentials
- [ ] Invalid credentials are rejected
- [ ] Lecturer cannot access coordinator/admin routes

## Workshop Submission

- [ ] Room names and effective capacities are visible
- [ ] Existing accepted and pending time slots are visible
- [ ] Missing course code is rejected with clear feedback
- [ ] Missing date/resources are rejected with clear feedback
- [ ] Non-positive headcount is rejected
- [ ] Over-capacity request is rejected
- [ ] Valid request appears as pending and does not create a confirmation

## Conflicts and Coordinator Decisions

- [ ] Earlier overlapping request wins
- [ ] A later request is not silently approved
- [ ] Coordinator can approve a pending booking
- [ ] Coordinator can reject a pending booking
- [ ] Larger-cohort override requires justification
- [ ] Override and displaced-booking outcomes are recorded

## Cancellation and Confirmation

- [ ] Lecturer cannot cancel another lecturer's booking
- [ ] Eligible pending/accepted future booking can be cancelled
- [ ] Cancelled booking status refreshes
- [ ] Cancelled/rejected/displaced bookings do not produce confirmations
- [ ] Accepted confirmation displays code, course, room, date, time, headcount and resources
- [ ] Confirmation link is shareable and owner-protected

## Data and Security

- [ ] Passwords remain hashed
- [ ] Login responses do not contain password material
- [ ] Data remains correct after a page refresh
- [ ] State-changing HTML forms include CSRF protection

## Evidence

Record actual result for every item: PASS, FAIL, or BLOCKED.
