# AGENTS.md

## Current state (2026-12-21)
- `Source Code/` is the Git repository root. It contains the Lab 1 demo application (three FastAPI services, Jinja2 UI, SQLite, tests, local Docker Compose) plus the canonical reference architecture and experimental security resources.
- **No CI/CD pipeline or automated image trust implementation exists yet.** `.github/workflows/` is absent. `security/scripts/` and `experiments/` are local pedagogical experiments, not pipeline components. The future pipeline design space is `docs/pipelines/` (not implemented or tested).
- Documentation is split into:
  - application docs at `docs/*.md` (`architecture.md`, `api.md`, `configuration.md`, `containerization.md`, `operations.md`);
  - canonical target architecture and evidence model in `docs/architecture/` (`overview.md`, `ci-architecture.md`, `security-model.md`, `decisions.md`, `evidence-model.md`; index: `docs/architecture/README.md`);
  - vulnerability policy and signing/attestation guidance in `docs/security/`;
  - experiment reports in `docs/experiments/` (`cosign.md`, `buildkit.md`, `trivy.md`, `verification.md`);
  - future pipeline design and roadmap in `docs/pipelines/` and `docs/roadmap.md`.
- Old conflicting docs (`docs/architecture/image-trust-architecture.md`, `docs/architecture/ci-cd-workflow.md`, `docs/experiments/01-…` to `03-…`) are replaced by redirection stubs; do not use their former content (`DEC-*`, BuildKit source of official proofs, Trivy scan in CD) as current guidance.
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
- **Current scope: CI only.** Build images from our own repository and produce verifiable evidence tied to the exact image digest: SBOM, provenance, vulnerability report/attestation, Cosign signatures, and publication in an OCI registry. Independent verification by the future delivery mechanism (`ARCH-PRV-03`) is decided, but Kubernetes, Argo CD, Kyverno, GitOps deployment, admission control, external/supplier image verification, air-gapped setups and a production platform are suspended or out of scope.
- Canonical decisions live in `docs/architecture/decisions.md` (French). The reference IDs are `ARCH-*`; the former `DEC-001`–`DEC-029` registry is historical only:
  - Validated: `ARCH-PRV-01` (GitHub Artifact Attestations for provenance, SLSA Provenance v1), `ARCH-PRV-02` (Cosign signs the image, SBOM and vulnerability attestation), `ARCH-PRV-03` (independent verification by the future delivery mechanism), `ARCH-SBOM-01` (Syft + CycloneDX JSON), `ARCH-SBOM-02` (SBOM verification limited to signature, authorized signer identity and exact digest; no dependency interpretation or vulnerability re-analysis), `ARCH-VULN-01` (Trivy exclusively in CI; no new scan in CD), `ARCH-VULN-02` (maximum report freshness of 24 hours at verification time and vulnerability DB freshness control).
  - Proposed: `ARCH-PRV-04` (strict provenance verification policy: OIDC issuer, repository, workflow, `main`, commit, exact digest, SLSA Provenance v1 type, required coherent fields).
  - To confirm: `ARCH-REG-01` (GHCR as official OCI registry; `localhost:5000` is a historical local registry only, never the target).
  - Suspended: `ARCH-CD-01` (Argo CD and Kyverno as CD mechanism) and `INFRA-01` (local three-VM Kubernetes cluster).
- **Target tool roles (not implemented):** GitHub Actions orchestrates CI; BuildKit builds images only and is not the official source of SBOM or provenance; Syft generates the CycloneDX JSON SBOM; GitHub Artifact Attestations produces SLSA Provenance v1; Trivy scans in CI only; Cosign signs the image, SBOM and vulnerability attestation. The target signature mode is Cosign keyless with GitHub OIDC workflow identity and an ephemeral certificate, with strict issuer/workflow verification; Sigstore transparency/privacy and registry configuration remain open questions. GHCR is proposed, not confirmed. Versions are not pinned.
- **Vulnerability policy:** `CRITICAL`/`HIGH` = refusal; `MEDIUM`/`LOW` = report; `UNKNOWN` = report and analyse; no waiver in the Lab. Any missing, invalid, inconsistent, stale or non-compliant evidence must be refused. Report freshness is at most 24 hours at verification time; DB dates/metadata must be checked. `nextUpdate` alone does not prove an effective update, and a scan is only a historical snapshot.
- Distinguish cryptographic validity, signer authorization, exact digest binding and policy compliance. Do not confuse a declared `builder-id` or other predicate field with the authenticated identity of the signing workflow. Cosign and GitHub Artifact Attestations are distinct mechanisms and are not interchangeable.
- Local Cosign experiments used a key pair with the private key kept outside the repository and `--insecure-ignore-tlog` for local verification only; this is not a production recommendation and not the target mode.
- Do not build custom vulnerability scanners, SBOM generators, signing systems, registries, or a CI/CD platform; integrate existing tools.
- External-supplier image verification is out of scope for Lab 1.
- **Do not turn local pedagogical experiments into architectural requirements or mandatory pipeline steps without an explicit decision.** Distinguish validated architecture, proposed/confirm/suspended decisions, experiments, actual implementation and remaining work.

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
- Experiment statuses are documented in `docs/experiments/README.md`: Cosign key/config and local image signature succeeded; BuildKit SBOM/provenance experiment succeeded locally as a historical experiment (not the target evidence source); Trivy scan/predicate succeeded technically but the image showed 62 `HIGH` findings and would be refused under the policy; Cosign attestation/structural verification is partial (Cosign `--type custom` wrapper uses generic `predicateType` with `predicate.Data`; resolve during pipeline design). No failed or abandoned experiment is documented.
- Remaining CI work (all not implemented): write and test GitHub Actions workflows, integrate BuildKit, Syft, GitHub Artifact Attestations, Trivy and Cosign keyless, define OCI evidence publication/lookup, confirm GHCR, validate `ARCH-PRV-04`, and implement/test freshness and refusal rules. Follow `docs/pipelines/README.md`, `docs/architecture/ci-architecture.md` and `docs/roadmap.md`; mark each element with its real status. CD, Argo CD, Kyverno and Kubernetes remain suspended.
- Keep `README.md`, `docs/**/*.md`, adjacent security/experiment READMEs, this file, `.gitignore` and Docker files in sync with verified commands and behavior. Preserve demo app behavior; do not move app directories or modify Dockerfiles/Compose without necessity.
