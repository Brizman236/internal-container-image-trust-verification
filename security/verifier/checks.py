"""Independent control checks for image signatures and attestations."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .evidence import (
    EvidenceError,
    ImageReference,
    clean_reason,
    decode_verified_statement,
    extract_claimed_predicate_type,
    format_utc,
    parse_rfc3339_utc,
)
from .policy import TrustPolicy

PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"

COSIGN_TIMEOUT_SECONDS = 90.0
GITHUB_API_TIMEOUT_SECONDS = 20.0
USER_AGENT = "container-image-trust-verifier/1.0"


class TechnicalError(Exception):
    """An operational failure (missing tool, timeout, transport error)."""


class CommandOutputError(TechnicalError):
    """A tool exited successfully but produced unusable output."""


class VerificationFailure(Exception):
    """A cryptographic or policy verification check did not pass."""


class GitHubApiError(TechnicalError):
    """GitHub REST API retrieval/processing failed."""


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass
class ControlResult:
    name: str
    status: str
    details: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "details": list(self.details)}


_TECHNICAL_STDERR_PATTERNS = (
    "dial tcp",
    "no such host",
    "connection refused",
    "connection reset",
    "connection timed out",
    "i/o timeout",
    "context deadline exceeded",
    "tls handshake timeout",
    "network is unreachable",
    "temporary failure in name resolution",
    "server misbehaving",
    "too many requests",
    "rate limit",
    "status code 429",
    "status code 500",
    "status code 502",
    "status code 503",
    "status code 504",
    "unexpected status code",
    "401 unauthorized",
    "403 forbidden",
    "authentication required",
    "manifest unknown",
    "failed to fetch",
    "error fetching",
    "error contacting",
    "proxyconnect",
    "no route to host",
    "timeout",
    "deadline exceeded",
    "unexpected eof",
    "temporary failure",
    "404 not found",
    "bad gateway",
    "service unavailable",
    "gateway timeout",
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def run_command(args: list[str], timeout: float = COSIGN_TIMEOUT_SECONDS) -> CommandResult:
    """Execute a command as an argument list without a shell."""

    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise TechnicalError(f"executable not found: {args[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        command = " ".join(args[:2])
        raise TechnicalError(f"command timed out after {timeout:.0f}s: {command}") from exc
    except OSError as exc:
        raise TechnicalError(f"failed to execute {args[0]}: {exc}") from exc
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )


def _is_technical_stderr(stderr: str) -> bool:
    lowered = stderr.lower()
    return any(pattern in lowered for pattern in _TECHNICAL_STDERR_PATTERNS)


def _validate_cosign_verify_output(stdout: str, target: ImageReference) -> None:
    text = stdout.strip()
    if not text:
        raise CommandOutputError("cosign verify returned empty output")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CommandOutputError(f"cosign verify returned malformed JSON: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise CommandOutputError("cosign verify output is not a non-empty JSON array")
    for item in data:
        if not isinstance(item, dict):
            raise CommandOutputError("cosign verify output contains a non-object item")
        critical = item.get("critical")
        if not isinstance(critical, dict):
            raise CommandOutputError("cosign verify output is missing critical data")
        image = critical.get("image")
        identity = critical.get("identity")
        if not isinstance(image, dict) or not isinstance(identity, dict):
            raise CommandOutputError("cosign verify output is missing image or identity data")
        digest = image.get("docker-manifest-digest")
        reference = identity.get("docker-reference")
        if not isinstance(digest, str) or not digest:
            raise CommandOutputError("cosign verify output is missing docker-manifest-digest")
        if digest != target.digest:
            raise VerificationFailure(
                f"verified image digest {digest} does not match target digest {target.digest}"
            )
        if not isinstance(reference, str) or not reference:
            raise CommandOutputError("cosign verify output is missing docker-reference")
        reference_name = reference.split("@", 1)[0]
        slash = reference_name.rfind("/")
        colon = reference_name.rfind(":")
        if colon > slash:
            reference_name = reference_name[:colon]
        if reference_name != target.repository:
            raise VerificationFailure(
                f"verified signature reference {reference!r} does not match "
                f"target repository {target.repository!r}"
            )


def _execute_cosign_verify(args: list[str], target: ImageReference) -> tuple[str, str | None]:
    try:
        result = run_command(args, COSIGN_TIMEOUT_SECONDS)
    except TechnicalError as exc:
        return ERROR, clean_reason(str(exc))
    if result.returncode != 0:
        reason = clean_reason(result.stderr or result.stdout)
        if _is_technical_stderr(result.stderr):
            return ERROR, reason
        return FAIL, reason
    try:
        _validate_cosign_verify_output(result.stdout, target)
    except CommandOutputError as exc:
        return ERROR, clean_reason(str(exc))
    except VerificationFailure as exc:
        return FAIL, clean_reason(str(exc))
    return PASS, None


def verify_image(target: ImageReference, policy: TrustPolicy) -> dict[str, ControlResult]:
    """Verify image signature, certificate identity and OIDC issuer separately."""

    names = ("signature", "certificate_identity", "certificate_oidc_issuer")
    if not policy.signature_required:
        return {
            name: ControlResult(name, PASS, ["signature verification not required by policy"])
            for name in names
        }

    wildcard = [
        "cosign",
        "verify",
        "--certificate-identity-regexp",
        ".*",
        "--certificate-oidc-issuer-regexp",
        ".*",
        target.canonical,
    ]
    status, reason = _execute_cosign_verify(wildcard, target)
    if status != PASS:
        reason = reason or "image signature verification failed"
        return {
            "signature": ControlResult("signature", status, [reason]),
            "certificate_identity": ControlResult(
                "certificate_identity",
                status,
                [f"certificate identity not established: {reason}"],
            ),
            "certificate_oidc_issuer": ControlResult(
                "certificate_oidc_issuer",
                status,
                [f"certificate OIDC issuer not established: {reason}"],
            ),
        }

    results: dict[str, ControlResult] = {
        "signature": ControlResult(
            "signature",
            PASS,
            ["image signature, certificate chain and transparency log verified"],
        )
    }
    identity_args = [
        "cosign",
        "verify",
        "--certificate-identity",
        policy.certificate_identity,
        "--certificate-oidc-issuer-regexp",
        ".*",
        target.canonical,
    ]
    identity_status, identity_reason = _execute_cosign_verify(identity_args, target)
    results["certificate_identity"] = ControlResult(
        "certificate_identity",
        identity_status,
        ["certificate identity matches policy"]
        if identity_status == PASS
        else [identity_reason or "certificate identity mismatch"],
    )
    issuer_args = [
        "cosign",
        "verify",
        "--certificate-identity-regexp",
        ".*",
        "--certificate-oidc-issuer",
        policy.certificate_oidc_issuer,
        target.canonical,
    ]
    issuer_status, issuer_reason = _execute_cosign_verify(issuer_args, target)
    results["certificate_oidc_issuer"] = ControlResult(
        "certificate_oidc_issuer",
        issuer_status,
        ["certificate OIDC issuer matches policy"]
        if issuer_status == PASS
        else [issuer_reason or "certificate OIDC issuer mismatch"],
    )
    return results


def download_attestations(target: ImageReference) -> str:
    """Download registry attestations as JSONL without trusting their content."""

    try:
        result = run_command(
            ["cosign", "download", "attestation", target.canonical], COSIGN_TIMEOUT_SECONDS
        )
    except TechnicalError:
        raise
    if result.returncode != 0:
        reason = clean_reason(result.stderr or result.stdout)
        raise TechnicalError(f"cosign download attestation failed: {reason}")
    return result.stdout


def fetch_github_run(owner: str, repo: str, run_id: str) -> dict[str, Any]:
    """Query the GitHub REST API for a workflow run (optional token from env)."""

    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs/{run_id}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=GITHUB_API_TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", None)
            if status != 200:
                raise GitHubApiError(f"GitHub API returned HTTP {status}")
            body = response.read()
    except urllib.error.HTTPError as exc:
        raise GitHubApiError(f"GitHub API returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = clean_reason(str(getattr(exc, "reason", exc)))
        raise GitHubApiError(f"GitHub API unavailable: {reason}") from exc
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubApiError("GitHub API returned malformed JSON") from exc
    if not isinstance(data, dict):
        raise GitHubApiError("GitHub API run response is not a JSON object")
    return data


@dataclass(frozen=True)
class GitHubRunCheck:
    status: str
    details: list[str]
    run_id: str

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "details": list(self.details), "run_id": self.run_id}


def get_github_run_check(
    run_id: str, commit: str, policy: TrustPolicy, cache: dict[str, dict[str, Any]]
) -> GitHubRunCheck:
    if run_id not in cache:
        try:
            data = fetch_github_run(policy.github_owner, policy.github_repo, run_id)
            cache[run_id] = {"data": data, "error": None}
        except TechnicalError as exc:
            cache[run_id] = {"data": None, "error": clean_reason(str(exc))}
    entry = cache[run_id]
    if entry["error"]:
        return GitHubRunCheck(ERROR, [entry["error"]], run_id)
    data = entry["data"]
    if not isinstance(data, dict):
        return GitHubRunCheck(ERROR, ["GitHub run info is not a JSON object"], run_id)
    if "id" in data and str(data.get("id")) != str(run_id):
        return GitHubRunCheck(
            ERROR,
            [f"GitHub run info id {data.get('id')!r} does not match requested run {run_id}"],
            run_id,
        )
    head_sha = data.get("head_sha")
    if not isinstance(head_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", head_sha):
        return GitHubRunCheck(ERROR, ["GitHub run info has missing or invalid head_sha"], run_id)
    head_sha = head_sha.lower()
    if head_sha == commit.lower():
        return GitHubRunCheck(
            PASS,
            [f"GitHub run {run_id} head_sha {head_sha} matches resolvedDependencies gitCommit"],
            run_id,
        )
    return GitHubRunCheck(
        FAIL,
        [
            f"GitHub run {run_id} head_sha {head_sha} does not match "
            f"resolvedDependencies gitCommit {commit.lower()}"
        ],
        run_id,
    )


def check_trivy_freshness(
    predicate: dict[str, Any], policy: TrustPolicy, now: datetime
) -> tuple[bool, str | None, dict[str, Any]]:
    """Check freshness using real Trivy cosign-vuln predicate timestamps."""

    metadata = predicate.get("metadata")
    if not isinstance(metadata, dict):
        return False, "Trivy predicate metadata is missing or invalid", {}
    try:
        started = parse_rfc3339_utc(
            metadata.get("scanStartedOn"), "predicate.metadata.scanStartedOn"
        )
        finished = parse_rfc3339_utc(
            metadata.get("scanFinishedOn"), "predicate.metadata.scanFinishedOn"
        )
    except EvidenceError as exc:
        return False, str(exc), {}
    info: dict[str, Any] = {
        "scan_started_on": format_utc(started),
        "scan_finished_on": format_utc(finished),
        "max_delay_seconds": policy.freshness_max_delay_seconds,
    }
    if finished < started:
        return False, "Trivy scanFinishedOn precedes scanStartedOn", info
    now_utc = now.astimezone(UTC)
    age_seconds = (now_utc - started).total_seconds()
    info["age_seconds"] = round(age_seconds, 3)
    if started > now_utc:
        return False, "Trivy scan timestamp is in the future", info
    if finished > now_utc:
        return False, "Trivy scan finished timestamp is in the future", info
    if age_seconds >= policy.freshness_max_delay_seconds:
        return (
            False,
            f"Trivy scan is too old: age {age_seconds:.1f}s >= "
            f"allowed {policy.freshness_max_delay_seconds:.1f}s",
            info,
        )
    return True, None, info


def _parse_invocation_id(
    value: Any, policy: TrustPolicy
) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(value, str) or not value.strip():
        return None, "runDetails.metadata.invocationId is missing or not a string"
    match = re.fullmatch(
        r"https://github\.com/([^/]+)/([^/]+)/actions/runs/([1-9][0-9]*)"
        r"(?:/attempts/([1-9][0-9]*))?",
        value.strip(),
    )
    if match is None:
        return None, "invocationId is not a recognized GitHub Actions run URL"
    owner, repo, run_id, attempt = match.groups()
    if (owner.lower(), repo.lower()) != (
        policy.github_owner.lower(),
        policy.github_repo.lower(),
    ):
        return (
            None,
            f"invocationId repository {owner}/{repo} does not match authorized repository "
            f"{policy.github_repository_slug}",
        )
    return {"run_id": run_id, "owner": owner, "repo": repo, "attempt": attempt}, None


def check_provenance_fields(predicate: dict[str, Any], policy: TrustPolicy) -> dict[str, Any]:
    failures: list[str] = []
    rules = policy.provenance
    build_definition = predicate.get("buildDefinition")
    run_details = predicate.get("runDetails")
    if not isinstance(build_definition, dict):
        failures.append("provenance buildDefinition is missing or not an object")
    if not isinstance(run_details, dict):
        failures.append("provenance runDetails is missing or not an object")

    if rules["build_type"].required:
        actual = build_definition.get("buildType") if isinstance(build_definition, dict) else None
        if actual != rules["build_type"].value:
            failures.append(
                "provenance buildType mismatch: expected "
                f"{rules['build_type'].value!r}, got {actual!r}"
            )

    workflow: Any = None
    if isinstance(build_definition, dict):
        external = build_definition.get("externalParameters")
        if isinstance(external, dict):
            workflow = external.get("workflow")
    if not isinstance(workflow, dict):
        workflow = {}
    for field_name, key in (
        ("workflow_ref", "ref"),
        ("workflow_repository", "repository"),
        ("workflow_path", "path"),
    ):
        rule = rules[field_name]
        if not rule.required:
            continue
        actual = workflow.get(key)
        if actual != rule.value:
            failures.append(
                f"provenance workflow.{key} mismatch: expected {rule.value!r}, got {actual!r}"
            )

    if rules["builder_id"].required:
        builder = run_details.get("builder") if isinstance(run_details, dict) else None
        actual_builder = builder.get("id") if isinstance(builder, dict) else None
        if actual_builder != rules["builder_id"].value:
            failures.append(
                f"provenance builder.id mismatch: expected {rules['builder_id'].value!r}, "
                f"got {actual_builder!r}"
            )

    invocation: dict[str, Any] | None = None
    metadata = run_details.get("metadata") if isinstance(run_details, dict) else None
    invocation_value = metadata.get("invocationId") if isinstance(metadata, dict) else None
    invocation, invocation_failure = _parse_invocation_id(invocation_value, policy)
    if invocation_failure:
        failures.append(invocation_failure)

    commit: str | None = None
    if rules["commit_digest"].required:
        dependencies = (
            build_definition.get("resolvedDependencies")
            if isinstance(build_definition, dict)
            else None
        )
        if not isinstance(dependencies, list):
            failures.append("provenance resolvedDependencies is missing or not a list")
        else:
            found = False
            commits: set[str] = set()
            expected_repository = rules["workflow_repository"].value
            for index, dependency in enumerate(dependencies):
                if not isinstance(dependency, dict):
                    continue
                uri = dependency.get("uri")
                if not isinstance(uri, str) or not uri:
                    continue
                base_uri = uri[4:] if uri.startswith("git+") else uri
                repository_part = base_uri.split("@", 1)[0]
                if repository_part != expected_repository:
                    continue
                found = True
                digest = dependency.get("digest")
                git_commit = digest.get("gitCommit") if isinstance(digest, dict) else None
                if not isinstance(git_commit, str) or not re.fullmatch(
                    r"[0-9a-fA-F]{40}", git_commit
                ):
                    failures.append(
                        f"resolvedDependencies[{index}] for authorized repository has "
                        "missing or invalid gitCommit"
                    )
                    continue
                commits.add(git_commit.lower())
            if not found:
                failures.append(
                    "resolvedDependencies has no entry for authorized repository "
                    f"{expected_repository}"
                )
            elif len(commits) > 1:
                failures.append(
                    "resolvedDependencies has conflicting gitCommit values for authorized "
                    f"repository: {', '.join(sorted(commits))}"
                )
            elif len(commits) == 1:
                commit = next(iter(commits))
    return {"failures": failures, "invocation": invocation, "commit": commit}


def evaluate_provenance(
    predicate: dict[str, Any],
    policy: TrustPolicy,
    github_cache: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    field_check = check_provenance_fields(predicate, policy)
    failures = list(field_check["failures"])
    invocation = field_check["invocation"]
    commit = field_check["commit"]
    commit_required = policy.provenance["commit_digest"].required

    if not commit_required:
        github = GitHubRunCheck(PASS, ["commit digest verification not required by policy"], "")
    elif invocation is not None and commit is not None:
        github = get_github_run_check(invocation["run_id"], commit, policy, github_cache)
    else:
        reasons: list[str] = []
        if invocation is None:
            reasons.append("GitHub run id unavailable: invalid or missing invocationId")
        if commit is None:
            reasons.append("authorized resolvedDependencies gitCommit unavailable")
        github = GitHubRunCheck(FAIL, reasons, "")

    if github.status != PASS:
        for detail in github.details:
            if detail not in failures:
                failures.append(detail)
    return {
        "ok": not failures and github.status == PASS,
        "failures": failures,
        "technical": github.status == ERROR,
        "github": github,
    }


def check_subject(
    statement: dict[str, Any], target: ImageReference
) -> tuple[bool, str | None, str | None]:
    subjects = statement.get("subject")
    if not isinstance(subjects, list) or not subjects:
        return False, "attestation statement has no subjects", "subject_invalid"
    for index, subject in enumerate(subjects):
        if not isinstance(subject, dict):
            return False, f"attestation subject[{index}] is not an object", "subject_invalid"
        name = subject.get("name")
        digest = subject.get("digest")
        if not isinstance(name, str) or not name:
            return False, f"attestation subject[{index}] has no repository name", "subject_invalid"
        if not isinstance(digest, dict) or not isinstance(digest.get("sha256"), str):
            return False, f"attestation subject[{index}] has no sha256 digest", "subject_invalid"
        if name != target.repository:
            return (
                False,
                f"attestation subject repository {name!r} does not match target repository "
                f"{target.repository!r}",
                "repository_mismatch",
            )
        if digest["sha256"].lower() != target.digest_hex:
            return (
                False,
                f"attestation subject digest sha256:{digest['sha256']} does not match target "
                f"digest {target.digest}",
                "digest_mismatch",
            )
    return True, None, None


@dataclass
class Evaluation:
    controls: dict[str, ControlResult]
    examined: list[dict[str, Any]]
    selected: list[dict[str, Any]]
    rejected: list[dict[str, Any]]
    technical_errors: list[str]


def _verify_attestation_bundle(
    bundle: dict[str, Any],
    predicate_type: str,
    target: ImageReference,
    policy: TrustPolicy,
) -> tuple[str, str, dict[str, Any] | None]:
    """Verify one bundle with Cosign before decoding any trusted statement."""

    try:
        with tempfile.TemporaryDirectory(prefix="trust-verifier-") as tmp_dir:
            bundle_path = Path(tmp_dir) / "bundle.json"
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
            result = run_command(
                [
                    "cosign",
                    "verify-blob-attestation",
                    "--bundle",
                    str(bundle_path),
                    "--certificate-identity",
                    policy.certificate_identity,
                    "--certificate-oidc-issuer",
                    policy.certificate_oidc_issuer,
                    "--type",
                    predicate_type,
                    "--digest",
                    target.digest_hex,
                    "--digestAlg",
                    "sha256",
                ],
                COSIGN_TIMEOUT_SECONDS,
            )
    except TechnicalError as exc:
        return "error", clean_reason(str(exc)), None
    except OSError as exc:
        return "error", f"failed to stage attestation bundle: {clean_reason(str(exc))}", None

    if result.returncode != 0:
        stderr = result.stderr or result.stdout
        reason = clean_reason(stderr)
        if "provided artifact digest does not match any digest in statement" in stderr.lower():
            return "digest_mismatch", reason, None
        if _is_technical_stderr(stderr):
            return "error", reason, None
        return "rejected", reason, None

    try:
        statement = decode_verified_statement(bundle)
    except EvidenceError as exc:
        return "rejected", f"verified bundle statement could not be decoded: {exc}", None
    if statement.get("predicateType") != predicate_type:
        return (
            "rejected",
            f"verified predicateType {statement.get('predicateType')!r} does not match "
            f"expected {predicate_type!r}",
            None,
        )
    return "verified", "", statement


def _parse_attestation_candidates(
    raw_output: str,
    policy: TrustPolicy,
    examined: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    candidates: dict[str, list[dict[str, Any]]] = {key: [] for key in policy.evidence}
    for index, line in enumerate(raw_output.splitlines()):
        if not line.strip():
            continue
        candidate_id = f"attestation-{index}"
        bundle_sha256 = "sha256:" + hashlib.sha256(line.encode("utf-8")).hexdigest()
        record: dict[str, Any] = {
            "id": candidate_id,
            "bundle_sha256": bundle_sha256,
            "media_type": None,
            "claimed_predicate_type": None,
            "outcome": "pending",
            "predicate_type": None,
            "reasons": [],
        }
        examined.append(record)
        try:
            bundle = json.loads(line)
        except json.JSONDecodeError as exc:
            reason = f"malformed attestation JSON: {clean_reason(str(exc))}"
            record["outcome"] = "rejected"
            record["reasons"] = [reason]
            rejected.append(
                {
                    "candidate_id": candidate_id,
                    "bundle_sha256": bundle_sha256,
                    "evidence": None,
                    "claimed_predicate_type": None,
                    "reasons": [reason],
                }
            )
            continue
        if isinstance(bundle, dict):
            media_type = bundle.get("mediaType")
            if isinstance(media_type, str):
                record["media_type"] = media_type
        try:
            claimed = extract_claimed_predicate_type(bundle)
        except EvidenceError as exc:
            reason = f"malformed attestation envelope: {exc}"
            record["outcome"] = "rejected"
            record["reasons"] = [reason]
            rejected.append(
                {
                    "candidate_id": candidate_id,
                    "bundle_sha256": bundle_sha256,
                    "evidence": None,
                    "claimed_predicate_type": None,
                    "reasons": [reason],
                }
            )
            continue
        record["claimed_predicate_type"] = claimed
        matching_keys = [
            key for key, rule in policy.evidence.items() if rule.predicate_type == claimed
        ]
        if not matching_keys:
            record["outcome"] = "ignored"
            record["reasons"] = [
                "predicate type is not required by this policy (claimed value is unverified)"
            ]
            continue
        required_keys = [key for key in matching_keys if policy.evidence[key].required]
        if not required_keys:
            record["outcome"] = "ignored"
            record["reasons"] = [
                "evidence type is not required by policy (claimed value is unverified)"
            ]
            continue
        evidence_key = required_keys[0]
        candidates[evidence_key].append(
            {"id": candidate_id, "index": index, "record": record, "bundle": bundle}
        )
    return candidates


def evaluate_image(target: ImageReference, policy: TrustPolicy, now: datetime) -> Evaluation:
    """Run all independent controls and preserve every candidate result."""

    now_utc = now.astimezone(UTC)
    examined: list[dict[str, Any]] = []
    selected: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    technical_errors: list[str] = []
    controls: dict[str, ControlResult] = {}

    def add_error(message: str) -> None:
        cleaned = clean_reason(message)
        if cleaned not in technical_errors:
            technical_errors.append(cleaned)

    image_controls = verify_image(target, policy)
    for name in ("signature", "certificate_identity", "certificate_oidc_issuer"):
        result = image_controls[name]
        controls[name] = result
        if result.status == ERROR:
            add_error(f"{name}: {result.details[0] if result.details else 'technical error'}")

    try:
        raw_output = download_attestations(target)
    except TechnicalError as exc:
        reason = clean_reason(str(exc))
        add_error(f"attestation download: {reason}")
        for key, rule in policy.evidence.items():
            controls[key] = ControlResult(
                key,
                ERROR if rule.required else PASS,
                [f"unable to retrieve attestations: {reason}"]
                if rule.required
                else ["not required by policy"],
            )
        controls["digest_consistency"] = ControlResult(
            "digest_consistency",
            ERROR if policy.digest_consistency_required else PASS,
            [f"attestations unavailable: {reason}"]
            if policy.digest_consistency_required
            else ["not required by policy"],
        )
        controls["freshness"] = ControlResult(
            "freshness",
            ERROR if policy.freshness_required else PASS,
            [f"attestations unavailable: {reason}"]
            if policy.freshness_required
            else ["not required by policy"],
        )
        controls["github_source_commit"] = ControlResult(
            "github_source_commit",
            ERROR if policy.evidence["provenance"].required else PASS,
            [f"provenance attestation unavailable: {reason}"]
            if policy.evidence["provenance"].required
            else ["not required by policy"],
        )
        return Evaluation(controls, examined, selected, rejected, technical_errors)

    candidates = _parse_attestation_candidates(raw_output, policy, examined, rejected)
    selected_by_type: dict[str, dict[str, Any] | None] = {
        key: None for key in policy.evidence
    }
    candidate_statuses: dict[str, list[dict[str, Any]]] = {
        key: [] for key in policy.evidence
    }
    freshness_attempts: list[dict[str, Any]] = []
    provenance_attempts: list[dict[str, Any]] = []
    github_cache: dict[str, dict[str, Any]] = {}

    for key, rule in policy.evidence.items():
        if not rule.required:
            controls[key] = ControlResult(key, PASS, ["not required by policy"])
            continue
        key_candidates = candidates[key]
        if not key_candidates:
            controls[key] = ControlResult(
                key,
                FAIL,
                [f"missing required {key} attestation (predicate type {rule.predicate_type})"],
            )
            continue
        for candidate in key_candidates:
            record = candidate["record"]
            candidate_id = candidate["id"]
            bundle = candidate["bundle"]
            status, reason, statement = _verify_attestation_bundle(
                bundle, rule.predicate_type, target, policy
            )
            if status == "error":
                message = f"technical error verifying {candidate_id}: {reason}"
                record["outcome"] = "rejected"
                record["reasons"] = [message]
                rejected.append(
                    {
                        "evidence": key,
                        "candidate_id": candidate_id,
                        "bundle_sha256": record["bundle_sha256"],
                        "claimed_predicate_type": record["claimed_predicate_type"],
                        "reasons": [message],
                        "category": "error",
                    }
                )
                candidate_statuses[key].append(
                    {"candidate_id": candidate_id, "category": "error", "reasons": [message]}
                )
                add_error(f"{key} {candidate_id}: {reason}")
                continue
            if status == "digest_mismatch":
                message = f"subject digest mismatch: {reason}"
                record["outcome"] = "rejected"
                record["reasons"] = [message]
                rejected.append(
                    {
                        "evidence": key,
                        "candidate_id": candidate_id,
                        "bundle_sha256": record["bundle_sha256"],
                        "claimed_predicate_type": record["claimed_predicate_type"],
                        "reasons": [message],
                        "category": "digest_mismatch",
                    }
                )
                candidate_statuses[key].append(
                    {
                        "candidate_id": candidate_id,
                        "category": "digest_mismatch",
                        "reasons": [message],
                    }
                )
                continue
            if status == "rejected":
                record["outcome"] = "rejected"
                record["reasons"] = [reason]
                rejected.append(
                    {
                        "evidence": key,
                        "candidate_id": candidate_id,
                        "bundle_sha256": record["bundle_sha256"],
                        "claimed_predicate_type": record["claimed_predicate_type"],
                        "reasons": [reason],
                    }
                )
                candidate_statuses[key].append(
                    {"candidate_id": candidate_id, "category": "rejected", "reasons": [reason]}
                )
                continue

            assert statement is not None
            record["predicate_type"] = statement.get("predicateType")
            subject_ok, subject_reason, subject_kind = check_subject(statement, target)
            if not subject_ok:
                message = subject_reason or "attestation subject does not match target image"
                record["outcome"] = "rejected"
                record["reasons"] = [message]
                rejected.append(
                    {
                        "evidence": key,
                        "candidate_id": candidate_id,
                        "bundle_sha256": record["bundle_sha256"],
                        "claimed_predicate_type": record["claimed_predicate_type"],
                        "reasons": [message],
                        "category": subject_kind,
                    }
                )
                candidate_statuses[key].append(
                    {
                        "candidate_id": candidate_id,
                        "category": subject_kind or "rejected",
                        "reasons": [message],
                    }
                )
                continue

            record["subject"] = {"name": target.repository, "digest": target.digest}
            predicate = statement.get("predicate")
            if not isinstance(predicate, dict):
                message = "attestation predicate is not a JSON object"
                record["outcome"] = "rejected"
                record["reasons"] = [message]
                rejected.append(
                    {
                        "evidence": key,
                        "candidate_id": candidate_id,
                        "bundle_sha256": record["bundle_sha256"],
                        "claimed_predicate_type": record["claimed_predicate_type"],
                        "reasons": [message],
                    }
                )
                candidate_statuses[key].append(
                    {"candidate_id": candidate_id, "category": "rejected", "reasons": [message]}
                )
                continue

            candidate_ok = True
            rejection_reasons: list[str] = []
            category = "rejected"
            if key == "vulnerability_report" and policy.freshness_required:
                fresh_ok, fresh_reason, fresh_info = check_trivy_freshness(
                    predicate, policy, now_utc
                )
                freshness_attempts.append(
                    {
                        "candidate_id": candidate_id,
                        "ok": fresh_ok,
                        "reason": fresh_reason,
                        "info": fresh_info,
                    }
                )
                if not fresh_ok:
                    candidate_ok = False
                    rejection_reasons.append(f"freshness check failed: {fresh_reason}")
            elif key == "provenance":
                provenance_result = evaluate_provenance(predicate, policy, github_cache)
                provenance_attempts.append(
                    {"candidate_id": candidate_id, "result": provenance_result}
                )
                if not provenance_result["ok"]:
                    candidate_ok = False
                    rejection_reasons.extend(provenance_result["failures"])
                    if provenance_result["technical"]:
                        category = "error"
                        github_result = provenance_result["github"]
                        add_error(
                            f"provenance {candidate_id}: " + "; ".join(github_result.details)
                        )

            if candidate_ok:
                selected_entry = {
                    "evidence": key,
                    "candidate_id": candidate_id,
                    "bundle_sha256": record["bundle_sha256"],
                    "predicate_type": rule.predicate_type,
                    "subject": {"name": target.repository, "digest": target.digest},
                }
                if selected_by_type[key] is None:
                    selected_by_type[key] = selected_entry
                    selected.append(selected_entry)
                    record["outcome"] = "selected"
                else:
                    record["outcome"] = "valid_unused"
                    record["reasons"] = [
                        "valid candidate; another candidate for this evidence type was selected"
                    ]
                candidate_statuses[key].append(
                    {"candidate_id": candidate_id, "category": "pass", "reasons": []}
                )
            else:
                record["outcome"] = "rejected"
                record["reasons"] = rejection_reasons or ["candidate verification failed"]
                rejected_entry: dict[str, Any] = {
                    "evidence": key,
                    "candidate_id": candidate_id,
                    "bundle_sha256": record["bundle_sha256"],
                    "claimed_predicate_type": record["claimed_predicate_type"],
                    "reasons": list(record["reasons"]),
                }
                if category == "error":
                    rejected_entry["category"] = "error"
                rejected.append(rejected_entry)
                candidate_statuses[key].append(
                    {
                        "candidate_id": candidate_id,
                        "category": category,
                        "reasons": list(record["reasons"]),
                    }
                )

        if selected_by_type[key] is not None:
            controls[key] = ControlResult(
                key,
                PASS,
                [
                    f"selected {selected_by_type[key]['candidate_id']} "
                    f"({rule.predicate_type})"
                ],
            )
        else:
            statuses = candidate_statuses[key]
            status = ERROR if any(item["category"] == "error" for item in statuses) else FAIL
            details: list[str] = []
            for item in statuses:
                for item_reason in item["reasons"]:
                    if item_reason not in details:
                        details.append(item_reason)
            controls[key] = ControlResult(
                key, status, details or ["no fully valid attestation candidate"]
            )

    if not policy.freshness_required:
        controls["freshness"] = ControlResult(
            "freshness", PASS, ["freshness not required by policy"]
        )
    elif selected_by_type["vulnerability_report"] is not None:
        selected_id = selected_by_type["vulnerability_report"]["candidate_id"]
        selected_attempt = next(
            (item for item in freshness_attempts if item["candidate_id"] == selected_id), None
        )
        details = ["Trivy scan timestamp satisfies the policy freshness window"]
        if selected_attempt and selected_attempt.get("info"):
            info = selected_attempt["info"]
            details = [
                f"Trivy scan timestamp {info.get('scan_started_on')} is fresh "
                f"(age {info.get('age_seconds')}s < max {info.get('max_delay_seconds')}s)"
            ]
        controls["freshness"] = ControlResult("freshness", PASS, details)
    elif freshness_attempts:
        details = [
            f"{item['candidate_id']}: {item['reason']}"
            for item in freshness_attempts
            if not item["ok"]
        ]
        controls["freshness"] = ControlResult(
            "freshness",
            FAIL,
            details or ["no vulnerability attestation satisfies the freshness window"],
        )
    else:
        vuln_status = controls["vulnerability_report"].status
        controls["freshness"] = ControlResult(
            "freshness",
            ERROR if vuln_status == ERROR else FAIL,
            ["no cryptographically verified vulnerability attestation with a scan timestamp"],
        )

    if not policy.digest_consistency_required:
        controls["digest_consistency"] = ControlResult(
            "digest_consistency", PASS, ["digest consistency not required by policy"]
        )
    else:
        mismatch_details: list[str] = []
        for key, rule in policy.evidence.items():
            if not rule.required or selected_by_type.get(key) is not None:
                continue
            for item in candidate_statuses[key]:
                if item["category"] in ("digest_mismatch", "repository_mismatch"):
                    for item_reason in item["reasons"]:
                        detail = f"{item.get('candidate_id')}: {item_reason}"
                        if detail not in mismatch_details:
                            mismatch_details.append(detail)
        required_keys = [key for key, rule in policy.evidence.items() if rule.required]
        selected_required = [
            key for key in required_keys if selected_by_type.get(key) is not None
        ]
        error_details: list[str] = []
        for key in required_keys:
            for item in candidate_statuses[key]:
                if item["category"] == "error":
                    for item_reason in item["reasons"]:
                        detail = f"{item.get('candidate_id')}: {item_reason}"
                        if detail not in error_details:
                            error_details.append(detail)
        if mismatch_details:
            controls["digest_consistency"] = ControlResult(
                "digest_consistency", FAIL, mismatch_details
            )
        elif required_keys and not selected_required:
            controls["digest_consistency"] = ControlResult(
                "digest_consistency",
                ERROR if error_details else FAIL,
                error_details
                or [
                    "no cryptographically verified attestation subject available for "
                    "digest consistency"
                ],
            )
        else:
            controls["digest_consistency"] = ControlResult(
                "digest_consistency",
                PASS,
                ["selected attestations match the target image repository and digest"],
            )

    if not policy.evidence["provenance"].required:
        controls["github_source_commit"] = ControlResult(
            "github_source_commit", PASS, ["provenance not required by policy"]
        )
    elif selected_by_type["provenance"] is not None:
        selected_id = selected_by_type["provenance"]["candidate_id"]
        selected_attempt = next(
            (
                item
                for item in provenance_attempts
                if item["candidate_id"] == selected_id
            ),
            None,
        )
        details = ["GitHub run head_sha matches resolvedDependencies gitCommit"]
        if selected_attempt:
            details = list(selected_attempt["result"]["github"].details)
        controls["github_source_commit"] = ControlResult(
            "github_source_commit", PASS, details
        )
    else:
        github_results = [item["result"]["github"] for item in provenance_attempts]
        if any(item.status == PASS for item in github_results):
            details = [
                detail
                for item in github_results
                if item.status == PASS
                for detail in item.details
            ]
            controls["github_source_commit"] = ControlResult(
                "github_source_commit", PASS, details
            )
        elif any(item.status == ERROR for item in github_results):
            details = [
                detail
                for item in github_results
                if item.status == ERROR
                for detail in item.details
            ]
            controls["github_source_commit"] = ControlResult(
                "github_source_commit", ERROR, details
            )
        elif github_results:
            details = [
                detail
                for item in github_results
                if item.status == FAIL
                for detail in item.details
            ]
            controls["github_source_commit"] = ControlResult(
                "github_source_commit", FAIL, details or ["GitHub head_sha check failed"]
            )
        else:
            prov_status = controls["provenance"].status
            controls["github_source_commit"] = ControlResult(
                "github_source_commit",
                ERROR if prov_status == ERROR else FAIL,
                [
                    "no cryptographically verified provenance attestation available "
                    "for GitHub source commit comparison"
                ],
            )

    return Evaluation(controls, examined, selected, rejected, technical_errors)
