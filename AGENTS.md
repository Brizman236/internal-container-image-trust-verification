# AGENTS.md

## Current state (2026-12-11)
- `Source Code/` contains the Lab 1 demo application: three FastAPI services, a Jinja2 web UI, SQLite storage, tests, and documentation. It is a Git repository.
- **No Dockerfile, no `docker-compose.yml`, no CI/CD, and no image trust tooling exist yet.** Those belong to the next phase of Lab 1; do not assume they exist.
- Runtime is local Python 3.11 + SQLite only. Verified commands:
  - Setup: `/usr/bin/python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
  - Run all: `python -m scripts.dev`
  - Tests: `python -m pytest` (35 tests)
  - Lint: `ruff check .`
  - Init/seed/reset: `python -m scripts.init_db`, `python -m scripts.seed`, `python -m scripts.reset_data [--yes]`
- Authoritative requirements are three French PDFs in `../Cahier de charges/`:
  - `Document de cadrage global.pdf` — initiative context.
  - `Document de cadrage - Internal Container Image Trust Verification.pdf` — active project.
  - `Document de cadrage - External Container Image Trust Verification.pdf` — separate project, deferred until the internal project closes.
- The `read` tool cannot open PDFs here; extract text with `pdftotext "../Cahier de charges/<file>.pdf" -`.

## Active project: Internal Container Image Trust Verification (Lab 1)
- Purpose: automatically verify images produced by our own CI/CD using existing specialized tools. Evidence: signature, provenance, SBOM, vulnerability report. Image identity is the digest.
- Decisions are accepted / rejected / pending based on a common trust policy; critical and high vulnerabilities block automatically.
- Candidate tools: Sigstore/Cosign, SLSA/in-toto, SPDX/CycloneDX, vulnerability scanner TBD. Final choices are intentionally open.
- Do not build custom vulnerability scanners, SBOM generators, signing systems, or a CI/CD platform; integrate existing tools.
- The final lab targets local Docker + Docker Compose. The demo app currently runs directly on Python; containerization is the next step.
- External-supplier image verification is out of scope for Lab 1; do not mix in the deferred External project.

## Implemented architecture
- One repository, one directory per service: `service_requests/`, `service_documents/`, `service_notifications/`, plus `shared/`, `scripts/`, `tests/`, `docs/`.
- Browser talks only to `service_requests` on port 8001 (BFF). It proxies to documents (8002) and notifications (8003) with short-lived HS256 internal JWTs (`sub`, `iss=service-requests`, `aud=lab-internal`, 300 s).
- Authentication: Argon2id, opaque session cookie (`HttpOnly`, `SameSite=Lax`, SHA-256 token hash in DB), per-session CSRF header `X-CSRF-Token`.
- Strict SQLite table ownership: `users`/`sessions`/`requests` → requests; `documents` → documents; `notifications` → notifications. No inter-service foreign keys; raw `sqlite3` with WAL, no ORM.
- Request statuses: `submitted → in_progress → processed|rejected`, `submitted → rejected`. Owner may change status as a documented demo simplification.
- Documents: PDF/PNG/JPEG/TXT, 10 MB default, UUID storage names, extension + magic-byte validation.
- Notifications are best-effort on writes (business operation succeeds if notifications is down); notification reads/proxying return 5xx on failure.
- Configuration lives in `shared/config.py` (pydantic-settings, `.env` at repo root). `INTERNAL_JWT_SECRET` is mandatory, min 16 chars. `.env`, `data/` and `.venv/` are ignored by Git.
- Demo accounts: `alice`, `bob`, `charlie`; password from `DEMO_PASSWORD` (default `Demo123!`).
- Code and business codes are English; UI and docs are French.

## Open decisions / next steps
- Container images, Dockerfiles, Compose file, and CI/CD pipelines are not created yet.
- Proof formats (signature, provenance, SBOM, vulnerability report) and the trust policy remain open until the image-trust phase.
- No roles/admin workflow, no pagination, no rate limiting, no TLS; these are documented demo limitations, not accidental gaps.
- If the app changes, keep `README.md`, `docs/*.md`, and this file in sync with verified commands and behavior.
