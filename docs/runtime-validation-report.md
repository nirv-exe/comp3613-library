# Runtime Validation Report

**Generated**: 2026-12-06
**Target**: `C:\Users\nirva\Desktop\School\UWI\Semester01-Yr03\COMP3613\comp3613-library`

## Summary

| Step | Status | Exit Code | Details |
|------|--------|-----------|---------|
| Docker capability | N/A | n/a | Docker unavailable; SQLite fallback selected for the isolated infra tier |
| Node.js | PASS | 0 | Node.js v20.3.1 available |
| Playwright install | PASS | 0 | Chromium/Chrome for Testing installed |
| Startup | FAIL | 1 | Uvicorn process started but sandbox HTTP loopback was unreachable |
| Integration/UAT | PASS | 0 | 4 UAT tests passed across three isolated SQLite pytest files |
| Existing full suite | FAIL | n/a (terminated) | Stalled in `test_admin_interface.py` inside Windows Starlette `TestClient`/asyncio `socketpair` initialization |
| E2E | UNVERIFIED | n/a | Browser binaries available, but local app HTTP endpoint was unreachable from the sandbox |

**Overall**: NEEDS_SIGNOFF

## Environment Verdict

```text
environment:
  docker: UNAVAILABLE — docker executable/daemon unavailable
  node: AVAILABLE — v20.3.1
  playwright: AVAILABLE — Chromium and Chrome for Testing installed
  infra-tier: FALLBACK(embedded/in-memory) — Docker unavailable; isolated SQLite database
  browser-tier: UNVERIFIED — Playwright installed, but local HTTP loopback was unreachable
startup: FAIL — python -m uvicorn app.main:app --host 127.0.0.1 --port 5000, /health unreachable
integration: PASS — exit_code: 0, passed: 4, failed: 0, skipped: 0, scope: isolated SQLite UAT services
e2e: UNVERIFIED — browser binaries installed, app endpoint unreachable
overall: NEEDS_SIGNOFF — deployed/local UAT requires verification outside this sandbox
```

## Executable UAT Assets

- `tests/uat/test_lecturer_workflow.py`
- `tests/uat/test_coordinator_workflow.py`
- `tests/uat/test_authorization_persistence.py`
- `docs/uat-checklist.md`

## Coverage

The UAT assets cover lecturer request/cancellation/persistence, validation/capacity, coordinator approval/rejection/history, authenticated login/hash checks, cross-lecturer authorization, and invalid confirmation retrieval.

## Blockers

- Docker is unavailable.
- The sandbox HTTP loopback did not serve the Uvicorn health endpoint.
- Starlette `TestClient` previously stalled in this Windows sandbox.
