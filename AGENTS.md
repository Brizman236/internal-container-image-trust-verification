# AGENTS.md

## Current state (2026-12-14)
- `Source Code/` contains the Lab 1 demo application: three FastAPI services, a Jinja2 web UI, SQLite storage, tests, documentation, and a local Docker Compose setup. It is a Git repository.
- **Docker runs locally: `Dockerfile` (multi-target), `compose.yaml`, `.dockerignore`. Still no CI/CD and no image trust tooling (signature, provenance, SBOM, vulnerability scan).** Those belong to the next phase of Lab 1.
- Containerization follows `docs/containerization.md`: keep SQLite, share one named Docker volume (`lab1-data`) across the three services, single-host Docker Compose, one `init-volume` service (busybox, root) that sets UID/GID 1000 permissions, and one one-shot `bootstrap` (schema + idempotent demo seed, no flag).
- Runtime is local Python 3.11 + SQLite, driven by a `Makefile`. Verified commands:
  - Setup: `make install` (creates `.venv`, installs `requirements-dev.txt`)
  - Run all: `make dev` (= `python -m scripts.dev`)
  - Run one service: `make requests`, `make documents`, `make notifications` (= `python -m scripts.serve <name>`); `--reload` is supported for development
  - Tests: `make test` (35 tests); lint: `make lint`; both: `make check`
  - Init/seed/reset: `make init`, `make seed`, `make reset` (`reset` asks for `RESET`; `python -m scripts.reset_data --yes` skips confirmation)
  - Docker: `docker compose up -d --build`, `docker compose ps`, `docker compose logs -f <service>`, `docker compose down` / `down -v` (destructive); healthchecks are Python-based because `python:3.11-slim` has no `curl`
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
- The final lab targets local Docker + Docker Compose. The demo app runs both directly on Python and via Compose; Dockerfiles and Compose exist (see `docs/containerization.md`).
- External-supplier image verification is out of scope for Lab 1; do not mix in the deferred External project.

## Implemented architecture
- One repository, one directory per service: `service_requests/`, `service_documents/`, `service_notifications/`, plus `shared/`, `scripts/`, `tests/`, `docs/`.
- Local commands live in the root `Makefile` (`make help`). `scripts/serve.py` starts exactly one service, reads host/port from `Settings`, and is the intended container command (`python -m scripts.serve <service>`); `scripts/dev.py` reuses it to run all three.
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
- Local containerization is implemented (shared named volume for SQLite, `init-volume` permissions, one unflagged one-shot bootstrap). CI/CD pipelines and image trust tooling are still absent.
- Before relying on the automatic bootstrap in non-demo environments, make `scripts.seed` atomic or resumable so a partial failure cannot leave a half-seeded database.
- Pin images by digest and add signature, provenance, SBOM, and vulnerability scanning in the next phase; the trust policy and proof formats remain open.
- No roles/admin workflow, no pagination, no rate limiting, no TLS; these are documented demo limitations, not accidental gaps.
- If the app changes, keep `README.md`, `docs/*.md`, this file, and the Docker files in sync with verified commands and behavior.
