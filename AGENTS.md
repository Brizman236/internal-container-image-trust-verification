# AGENTS.md

## Current state (2026-12-19)
- `Source Code/` is the Git repository root. It contains the Lab 1 demo application (three FastAPI services, Jinja2 UI, SQLite, tests, local Docker Compose) plus the reference architecture and experimental security resources.
- **No CI/CD pipeline or automated image trust implementation exists yet.** `security/scripts/` and `experiments/` are local pedagogical experiments, not pipeline components. The future pipeline design space is `docs/pipelines/` (not implemented or tested).
- Documentation is split into:
  - application docs at `docs/*.md` (`architecture.md`, `api.md`, `configuration.md`, `containerization.md`, `operations.md`);
  - target architecture and decisions in `docs/architecture/image-trust-architecture.md` (index: `docs/architecture/README.md`);
  - experiment reports in `docs/experiments/`;
  - future pipeline design/implementation in `docs/pipelines/README.md`.
- Security resources:
  - `security/README.md` explains scripts/configs, prerequisites and precautions;
  - `security/scripts/` has four experimental Bash scripts (`extract-trivy-metadata.sh`, `build-vulnerability-predicate.sh`, `verify-vulnerability-predicate.sh`, `verify-vulnerability-subject.sh`). Defaults read/write ignored `.lab-artifacts/trivy/`; paths are repo-root anchored;
  - `security/config/trust/cosign.pub` is the **experimental** public key/trust anchor only (not production/universal);
  - `security/config/cosign/signing-config.json` is non-sensitive signing config;
  - the private key (`cosign.key`) must never be copied into the repo.
- `experiments/{cosign,buildkit,trivy,verification}/` contains READMEs; only small Trivy examples are versioned (`experiments/trivy/examples/metadata.json`, `vulnerability-predicate-summary.json`). Raw Trivy reports/predicates/attestations/logs are large, temporary and ignored. `.lab-artifacts/` is ignored and reserved for local outputs.
- Containerization follows `docs/containerization.md`: keep SQLite, share one named Docker volume (`lab1-data`) across the three services, single-host Docker Compose, one `init-volume` service (busybox, root) setting UID/GID 1000 permissions, and one one-shot `bootstrap` (schema + idempotent demo seed, no flag).
- Runtime is local Python 3.11 + SQLite, driven by a `Makefile`. Verified commands:
  - Setup: `make install` (creates `.venv`, installs `requirements-dev.txt`)
  - Run all: `make dev` (= `python -m scripts.dev`)
  - Run one service: `make requests`, `make documents`, `make notifications` (= `python -m scripts.serve <name>`); `--reload` supports development
  - Tests: `make test` (35 tests); lint: `make lint`; both: `make check`
  - Init/seed/reset: `make init`, `make seed`, `make reset` (`reset` asks for `RESET`; `python -m scripts.reset_data --yes` skips confirmation)
  - Docker: `docker compose config`, `docker compose up -d --build`, `docker compose ps`, `docker compose logs -f <service>`, `docker compose down` / `down -v` (destructive); healthchecks use Python `urllib` because `python:3.11-slim` has no `curl`
  - Security experiment checks (after placing local artifacts in `.lab-artifacts/trivy/`): `./security/scripts/extract-trivy-metadata.sh`, `./security/scripts/build-vulnerability-predicate.sh`, `./security/scripts/verify-vulnerability-predicate.sh`, `./security/scripts/verify-vulnerability-subject.sh ...`
- `.gitignore` excludes private keys (`cosign.key`, `*.key`, `*.pem`, etc.), real `.env` files (`.env.example` kept), generated Trivy/vulnerability reports, recovered attestations, logs, temporary verification files, `.lab-artifacts/`, Python caches/venv and app `data/`.

## Active project: Internal Container Image Trust Verification (Lab 1)
- Purpose: automatically verify images produced by our own CI/CD using existing specialized tools. Evidence: image signature, provenance, SBOM, vulnerability report; image identity is the digest.
- Decisions are accepted/rejected based on a common trust policy; `CRITICAL`/`HIGH` vulnerabilities block automatically, `MEDIUM`/`LOW` are reported, `UNKNOWN` is reported and analysed; no waiver in the Lab.
- Reference tools/format orientations: BuildKit, SPDX, SLSA Provenance v1, Trivy, Cosign, in-toto/DSSE, OCI registry; versions not pinned.
- Reference architecture: `docs/architecture/image-trust-architecture.md` (French). Decision records DEC-001 to DEC-029 are in chapter 14:
  - Validated: DEC-001 to DEC-014 (scope internal images only, four mandatory proofs tied to digest, CI/CD separation, digest identity, stop at decision/no deployment, tool orientations, vulnerability policy, no waiver, experimental vulnerability predicate, freshness principle, post-acceptance evolution, unique `labs-ci-builder` identity, provenance authentication, OCI publication/retrieval).
  - To confirm: DEC-015 (proof discovery/registry), DEC-016 (internal bootstrap image scope), DEC-017 (freshness thresholds), DEC-018 (key protection/rotation/revocation), DEC-019 (CI/CD platform/topology), DEC-020 (retention/audit), DEC-028 (multi-arch digest target).
  - Proposed: DEC-021 (OIDC/workflow identities), DEC-022 (multi-environment policies), DEC-023 (advanced exceptions), DEC-025 (continuous workload control), DEC-026 (admin UI).
  - Deferred: DEC-024 (deployment), DEC-027 (proprietary trust engine/API/CLI), DEC-029 (external-supplier images).
- Do not build custom vulnerability scanners, SBOM generators, signing systems, or a CI/CD platform; integrate existing tools.
- External-supplier image verification is out of scope for Lab 1 and deferred to a separate project.
- **Do not turn local pedagogical experiments into architectural requirements or mandatory pipeline steps without an explicit decision.** Distinguish decided architecture, experiments, actual implementation and remaining work.

## Implemented architecture
- One repository, one directory per service: `service_requests/`, `service_documents/`, `service_notifications/`, plus `shared/`, `scripts/`, `tests/`, `docs/`.
- Local commands live in root `Makefile` (`make help`). `scripts/serve.py` starts exactly one service, reads host/port from `Settings`, and is the intended container command (`python -m scripts.serve <service>`); `scripts/dev.py` reuses it to run all three.
- Browser talks only to `service_requests` on port 8001 (BFF). It proxies to documents (8002) and notifications (8003) with short-lived HS256 internal JWTs (`sub`, `iss=service-requests`, `aud=lab-internal`, 300 s).
- Authentication: Argon2id, opaque session cookie (`HttpOnly`, `SameSite=Lax`, SHA-256 token hash in DB), per-session CSRF header `X-CSRF-Token`.
- Strict SQLite table ownership: `users`/`sessions`/`requests` → requests; `documents` → documents; `notifications` → notifications. No inter-service foreign keys; raw `sqlite3` with WAL, no ORM.
- Request statuses: `submitted → in_progress → processed|rejected`, `submitted → rejected`. Owner may change status as a documented demo simplification.
- Documents: PDF/PNG/JPEG/TXT, 10 MB default, UUID storage names, extension + magic-byte validation.
- Notifications are best-effort on writes (business operation succeeds if notifications is down); notification reads/proxying return 5xx on failure.
- Configuration lives in `shared/config.py` (pydantic-settings, `.env` at repo root). `INTERNAL_JWT_SECRET` is mandatory, min 16 chars. `.env`, `data/` and `.venv/` are ignored by Git.
- Demo accounts: `alice`, `bob`, `charlie`; password from `DEMO_PASSWORD` (default `Demo123!`).
- Code and business codes are English; UI, docs and experiment reports are French.

## Open decisions / next steps
- Local containerization is implemented (shared named volume for SQLite, `init-volume` permissions, one unflagged one-shot bootstrap). Before relying on automatic bootstrap outside demo environments, make `scripts.seed` atomic or resumable.
- Experiment statuses are documented in `docs/experiments/README.md`: key/config and Trivy scan/predicate experiments succeeded locally; Cosign attestation/structural verification is partial (observed Cosign `--type custom` wrapper differs from target direct custom predicate type; resolve during pipeline design); BuildKit experiment not documented; no failed/abandoned experiment documented.
- Pin images by digest and design/implement signature, provenance, SBOM, vulnerability scan, independent verification and trust policy in the next phase. Follow `docs/pipelines/README.md` and mark each element Proposed/Decided/Implemented/Tested.
- Keep `README.md`, `docs/**/*.md`, this file, `.gitignore` and Docker files in sync with verified commands and behavior. Preserve demo app behavior; do not move app directories or modify Dockerfiles/Compose without necessity.
