"""Mocked end-to-end tests for the local container image trust verifier.

No test contacts GHCR, GitHub or executes the real Cosign binary.  Attestation
JSON fixtures are sanitized copies of the structures produced by this
repository's workflow (Syft CycloneDX, Trivy cosign-vuln, actions/attest v4).
"""

from __future__ import annotations

import base64
import copy
import json
import urllib.error
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from security.verifier import checks, verify
from security.verifier.evidence import parse_image_reference
from security.verifier.policy import load_policy

FIXTURES = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = REPO_ROOT / "security/config/trust/trust-policy.yaml"

TARGET_REPO = "ghcr.io/brizman236/requests"
TARGET_DIGEST_HEX = "706ff602f63a8053bb089a64aa5f9d477f8974672eecf1bae10ae1bd3e4f84ad"
TARGET_DIGEST = f"sha256:{TARGET_DIGEST_HEX}"
TARGET = f"{TARGET_REPO}@{TARGET_DIGEST}"
REPORT_FILE = "requests-706ff602f63a.json"
NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)

EXPECTED_IDENTITY = (
    "https://github.com/Brizman236/internal-container-image-trust-verification/"
    ".github/workflows/ci.yml@refs/heads/main"
)
EXPECTED_ISSUER = "https://token.actions.githubusercontent.com"
VALID_SIGNATURE = b"fixture-valid-signature"
INVALID_SIGNATURE = b"fixture-invalid-signature"


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_statement(name: str) -> dict[str, Any]:
    statements = {
        "sbom": "sbom-statement.json",
        "vulnerability": "vulnerability-statement.json",
        "provenance": "provenance-statement.json",
    }
    return copy.deepcopy(load_fixture(statements[name]))


def make_bundle(
    statement: dict[str, Any],
    *,
    signature: bytes = VALID_SIGNATURE,
    payload_override: str | None = None,
) -> dict[str, Any]:
    payload = payload_override
    if payload is None:
        encoded = json.dumps(statement, separators=(",", ":")).encode("utf-8")
        payload = base64.b64encode(encoded).decode("ascii")
    return {
        "mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json",
        "verificationMaterial": {
            "certificate": {"rawBytes": "Zml4dHVyZS1jZXJ0aWZpY2F0ZQ=="},
            "tlogEntries": [
                {
                    "logIndex": "1",
                    "logId": {"keyId": "Zml4dHVyZS1sb2ctaWQ="},
                    "kindVersion": {"kind": "hashedrekord", "version": "0.0.1"},
                }
            ],
            "timestampVerificationData": {"rfc3161Timestamps": []},
        },
        "dsseEnvelope": {
            "payloadType": "application/vnd.in-toto+json",
            "payload": payload,
            "signatures": [{"sig": base64.b64encode(signature).decode("ascii")}],
        },
    }


def decode_bundle_statement(bundle: dict[str, Any]) -> dict[str, Any]:
    payload = bundle["dsseEnvelope"]["payload"]
    return json.loads(base64.b64decode(payload).decode("utf-8"))


def flag_value(args: list[str], flag: str) -> str | None:
    if flag not in args:
        return None
    index = args.index(flag)
    return args[index + 1] if index + 1 < len(args) else ""


class FakeCosign:
    """Deterministic stand-in for Cosign v3.1.6 commands used by the verifier."""

    def __init__(self, target_repository: str = TARGET_REPO, digest: str = TARGET_DIGEST):
        self.target_repository = target_repository
        self.digest = digest
        self.bundles: list[dict[str, Any]] = []
        self.calls: list[list[str]] = []
        self.image_signature_valid = True
        self.image_technical_error: str | None = None
        self.image_cert_identity = EXPECTED_IDENTITY
        self.image_cert_issuer = EXPECTED_ISSUER
        self.image_manifest_digest = digest
        self.attestation_technical_error: str | None = None
        self.attestation_cert_identity = EXPECTED_IDENTITY
        self.attestation_cert_issuer = EXPECTED_ISSUER
        self.download_error: str | None = None
        self.download_raw: str | None = None
        self.attestation_technical_exception: Exception | None = None

    def run_command(
        self, args: list[str], timeout: float = checks.COSIGN_TIMEOUT_SECONDS
    ) -> checks.CommandResult:
        assert isinstance(args, list)
        assert timeout > 0
        self.calls.append(list(args))
        if self.attestation_technical_exception is not None:
            raise self.attestation_technical_exception
        assert args[0] == "cosign"
        if args[1] == "verify":
            return self._verify(args)
        if args[1] == "download":
            return self._download(args)
        if args[1] == "verify-blob-attestation":
            return self._verify_blob(args)
        raise AssertionError(f"unexpected cosign command: {args}")

    def _verify(self, args: list[str]) -> checks.CommandResult:
        if self.image_technical_error:
            return checks.CommandResult(1, "", f"Error: {self.image_technical_error}")
        if not self.image_signature_valid:
            return checks.CommandResult(
                1, "", "Error: no matching signatures: none of the signatures were verified"
            )
        identity = flag_value(args, "--certificate-identity")
        identity_regexp = flag_value(args, "--certificate-identity-regexp")
        if identity is None and identity_regexp is None:
            return checks.CommandResult(
                1,
                "",
                "Error: --certificate-identity or --certificate-identity-regexp is "
                "required for verification in keyless mode",
            )
        if identity is not None and identity != self.image_cert_identity:
            return checks.CommandResult(
                1,
                "",
                "Error: no matching signatures: none of the signatures were verified\n"
                "no matching CertificateIdentity found, expected SAN value "
                f'"{identity}", got "{self.image_cert_identity}"',
            )
        issuer = flag_value(args, "--certificate-oidc-issuer")
        issuer_regexp = flag_value(args, "--certificate-oidc-issuer-regexp")
        if issuer is None and issuer_regexp is None:
            return checks.CommandResult(
                1,
                "",
                "Error: --certificate-oidc-issuer or --certificate-oidc-issuer-regexp "
                "is required for verification in keyless mode",
            )
        if issuer is not None and issuer != self.image_cert_issuer:
            return checks.CommandResult(
                1,
                "",
                "Error: no matching signatures: none of the signatures were verified\n"
                f'expected issuer value "{issuer}", got "{self.image_cert_issuer}"',
            )
        output = [
            {
                "critical": {
                    "identity": {"docker-reference": self.target_repository},
                    "image": {"docker-manifest-digest": self.image_manifest_digest},
                    "type": "https://sigstore.dev/cosign/sign/v1",
                },
                "optional": None,
            }
        ]
        return checks.CommandResult(
            0,
            json.dumps(output),
            f"Verification for {self.target_repository} --\n"
            "The following checks were performed on each of these signatures:\n"
            "  - The cosign claims were validated\n"
            "  - Existence of the claims in the transparency log was verified offline\n",
        )

    def _download(self, args: list[str]) -> checks.CommandResult:
        assert args == [
            "cosign",
            "download",
            "attestation",
            f"{self.target_repository}@{self.digest}",
        ]
        if self.download_error:
            return checks.CommandResult(1, "", f"Error: {self.download_error}")
        if self.download_raw is not None:
            return checks.CommandResult(0, self.download_raw, "")
        lines = "".join(
            json.dumps(bundle, separators=(",", ":")) + "\n" for bundle in self.bundles
        )
        return checks.CommandResult(0, lines, "")

    def _verify_blob(self, args: list[str]) -> checks.CommandResult:
        if self.attestation_technical_error:
            return checks.CommandResult(1, "", f"Error: {self.attestation_technical_error}")
        bundle_path = Path(flag_value(args, "--bundle") or "")
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        statement = decode_bundle_statement(bundle)
        identity = flag_value(args, "--certificate-identity")
        issuer = flag_value(args, "--certificate-oidc-issuer")
        if identity != self.attestation_cert_identity:
            return checks.CommandResult(
                1,
                "",
                "Error: failed to verify certificate identity: expected "
                f"{identity!r}, got {self.attestation_cert_identity!r}",
            )
        if issuer != self.attestation_cert_issuer:
            return checks.CommandResult(
                1,
                "",
                "Error: failed to verify certificate identity: expected issuer "
                f"{issuer!r}, got {self.attestation_cert_issuer!r}",
            )
        signature_b64 = bundle["dsseEnvelope"]["signatures"][0]["sig"]
        signature = base64.b64decode(signature_b64)
        if signature != VALID_SIGNATURE:
            return checks.CommandResult(
                1, "", "Error: failed to verify signature: signature verification failed"
            )
        expected_type = flag_value(args, "--type")
        actual_type = statement.get("predicateType")
        if expected_type != actual_type:
            return checks.CommandResult(
                1,
                "",
                f"Error: invalid predicate type, expected {expected_type}, got {actual_type}",
            )
        digest = flag_value(args, "--digest")
        subject_digests = [
            subject.get("digest", {}).get("sha256", "")
            for subject in statement.get("subject", [])
            if isinstance(subject, dict)
        ]
        if digest not in subject_digests:
            return checks.CommandResult(
                1,
                "",
                "Error: failed to verify signature: provided artifact digest does not "
                "match any digest in statement",
            )
        return checks.CommandResult(0, "", "Verified OK\n")


class FakeHTTPResponse:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> FakeHTTPResponse:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


class FakeGitHub:
    """Fake urllib opener for the GitHub REST API."""

    def __init__(
        self,
        run_data: dict[str, Any] | None = None,
        *,
        exception: Exception | None = None,
        status: int = 200,
        body: bytes | None = None,
    ):
        self.run_data = run_data if run_data is not None else load_fixture("github-run.json")
        self.exception = exception
        self.status = status
        self.body = body
        self.requests: list[Any] = []

    def urlopen(self, request: Any, timeout: float | None = None) -> FakeHTTPResponse:
        self.requests.append(request)
        assert timeout is not None and timeout > 0
        if self.exception is not None:
            raise self.exception
        body = self.body
        if body is None:
            body = json.dumps(self.run_data).encode("utf-8")
        return FakeHTTPResponse(self.status, body)


def default_bundles() -> list[dict[str, Any]]:
    return [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
    ]


def install_mocks(
    monkeypatch: pytest.MonkeyPatch,
    fake_cosign: FakeCosign,
    github: FakeGitHub | None = None,
) -> FakeGitHub:
    monkeypatch.setattr(checks, "run_command", fake_cosign.run_command)
    fake_github = github if github is not None else FakeGitHub()
    monkeypatch.setattr(checks.urllib.request, "urlopen", fake_github.urlopen)
    return fake_github


def execute_cli(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    fake_cosign: FakeCosign,
    github: FakeGitHub | None = None,
    *,
    policy: Path | None = None,
    image: str = TARGET,
    now: datetime = NOW,
) -> tuple[int, str, str, Path, dict[str, Any] | None]:
    install_mocks(monkeypatch, fake_cosign, github)
    argv = ["--image", image]
    if policy is not None:
        argv.extend(["--policy", str(policy)])
    code = verify.main(argv, reports_dir=tmp_path, now=now)
    captured = capsys.readouterr()
    report_path = tmp_path / REPORT_FILE
    report = (
        json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else None
    )
    return code, captured.out, captured.err, report_path, report


def statuses(report: dict[str, Any]) -> dict[str, str]:
    return {name: control["status"] for name, control in report["controls"].items()}


def test_valid_image_is_accepted_with_report_and_terminal_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)  # default policy/report paths must not depend on CWD
    fake = FakeCosign()
    fake.bundles = default_bundles()
    github = FakeGitHub()
    code, out, err, report_path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake, github
    )

    assert code == 0
    assert err == ""
    assert report is not None
    assert report_path.name == REPORT_FILE
    assert report["final_decision"] == "ACCEPT"
    assert report["verification_timestamp"] == "2026-12-24T15:00:00Z"
    assert report["verifier"] == {
        "name": verify.VERIFIER_NAME,
        "version": verify.VERIFIER_VERSION,
    }
    assert report["target"] == {
        "image": TARGET,
        "reference": TARGET,
        "repository": TARGET_REPO,
        "digest": TARGET_DIGEST,
    }
    assert report["policy"]["path"] == str(POLICY_PATH.resolve())
    assert report["policy"]["identifier"].startswith("sha256:")
    assert len(report["policy"]["identifier"]) == len("sha256:") + 64
    assert len(report["attestations"]["examined"]) == 3
    assert len(report["attestations"]["selected"]) == 3
    assert report["attestations"]["rejected"] == []
    assert report["technical_errors"] == []
    assert set(statuses(report)) == {
        "signature",
        "certificate_identity",
        "certificate_oidc_issuer",
        "sbom",
        "vulnerability_report",
        "provenance",
        "digest_consistency",
        "freshness",
        "github_source_commit",
    }
    assert all(status == "PASS" for status in statuses(report).values())

    assert f"Image: {TARGET}" in out
    for label in (
        "Signature",
        "Certificate identity",
        "OIDC issuer",
        "SBOM",
        "Vulnerability report",
        "SLSA provenance",
        "Digest consistency",
        "Freshness",
        "GitHub source commit",
    ):
        assert f"[PASS] {label}" in out
    assert "FINAL DECISION: ACCEPT" in out
    assert "FINAL DECISION: REJECT" not in out
    assert f"Report: {report_path}" in out
    assert any(
        request.full_url.endswith("/actions/runs/51580239596")
        for request in github.requests
    )
    assert all(isinstance(call, list) for call in fake.calls)


@pytest.mark.parametrize(
    "image",
    [
        "ghcr.io/brizman236/requests:latest",
        "ghcr.io/brizman236/requests",
        "ghcr.io/brizman236/requests@sha256:abc123",
        "ghcr.io/brizman236/requests@sha512:" + "a" * 128,
        "ghcr.io/brizman236/requests@sha256:" + "g" * 64,
        "ghcr.io/Brizman236/Requests@sha256:" + TARGET_DIGEST_HEX,
    ],
)
def test_tag_only_and_invalid_digest_references_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    image: str,
) -> None:
    monkeypatch.setattr(
        checks, "run_command", lambda *a, **k: pytest.fail("cosign must not run")
    )
    code = verify.main(
        ["--image", image], reports_dir=tmp_path, now=NOW
    )
    captured = capsys.readouterr()
    assert code != 0
    assert "FINAL DECISION: REJECT" in captured.out
    assert "ACCEPT" not in captured.out
    assert not list(tmp_path.iterdir())


def test_invalid_image_signature_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    fake.image_signature_valid = False
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "FAIL"
    assert statuses(report)["certificate_identity"] == "FAIL"
    assert statuses(report)["certificate_oidc_issuer"] == "FAIL"
    assert statuses(report)["sbom"] == "PASS"
    assert "[FAIL] Signature" in out
    assert "FINAL DECISION: REJECT" in out


def test_wrong_certificate_identity_rejects_without_hiding_other_controls(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    fake.image_cert_identity = (
        "https://github.com/attacker/repo/.github/workflows/ci.yml@refs/heads/main"
    )
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "PASS"
    assert statuses(report)["certificate_identity"] == "FAIL"
    assert statuses(report)["certificate_oidc_issuer"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"
    assert "expected SAN value" in " ".join(
        report["controls"]["certificate_identity"]["details"]
    )
    assert "[FAIL] Certificate identity" in out


def test_wrong_oidc_issuer_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    fake.image_cert_issuer = "https://accounts.google.com"
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "PASS"
    assert statuses(report)["certificate_identity"] == "PASS"
    assert statuses(report)["certificate_oidc_issuer"] == "FAIL"
    assert "expected issuer value" in " ".join(
        report["controls"]["certificate_oidc_issuer"]["details"]
    )
    assert "[FAIL] OIDC issuer" in out


def test_missing_sbom_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["sbom"] == "FAIL"
    assert statuses(report)["vulnerability_report"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"
    assert statuses(report)["digest_consistency"] == "PASS"
    assert "missing required sbom attestation" in " ".join(
        report["controls"]["sbom"]["details"]
    )


def test_missing_vulnerability_report_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["vulnerability_report"] == "FAIL"
    assert statuses(report)["freshness"] == "FAIL"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"


def test_missing_provenance_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["provenance"] == "FAIL"
    assert statuses(report)["github_source_commit"] == "FAIL"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["freshness"] == "PASS"


def test_wrong_digest_attestation_rejects_and_is_preserved(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    bad_sbom = make_statement("sbom")
    bad_sbom["subject"][0]["digest"]["sha256"] = "1" * 64
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(bad_sbom),
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["sbom"] == "FAIL"
    assert statuses(report)["digest_consistency"] == "FAIL"
    assert statuses(report)["vulnerability_report"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"
    rejected = report["attestations"]["rejected"]
    assert len(rejected) == 1
    assert rejected[0]["evidence"] == "sbom"
    assert rejected[0]["category"] == "digest_mismatch"
    assert "provided artifact digest does not match" in " ".join(rejected[0]["reasons"])


def test_same_digest_in_another_repository_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    wrong_repo = make_statement("sbom")
    wrong_repo["subject"][0]["name"] = "ghcr.io/brizman236/other-service"
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(wrong_repo),
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["sbom"] == "FAIL"
    assert statuses(report)["digest_consistency"] == "FAIL"
    rejected = report["attestations"]["rejected"]
    assert len(rejected) == 1
    assert rejected[0]["category"] == "repository_mismatch"
    assert "ghcr.io/brizman236/other-service" in " ".join(rejected[0]["reasons"])
    assert "does not match target repository" in " ".join(rejected[0]["reasons"])


def test_multiple_attestations_accept_when_one_candidate_is_fully_valid(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    bad_sbom = make_statement("sbom")
    bad_sbom["subject"][0]["digest"]["sha256"] = "2" * 64
    extra_statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": TARGET_REPO,
                "digest": {"sha256": TARGET_DIGEST_HEX},
            }
        ],
        "predicateType": "https://example.invalid/custom-attestation/v1",
        "predicate": {"custom": True},
    }
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(bad_sbom),
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
        make_bundle(extra_statement),
    ]
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 0
    assert report is not None
    assert report["final_decision"] == "ACCEPT"
    assert all(status == "PASS" for status in statuses(report).values())
    assert report["attestations"]["examined"][0]["outcome"] == "rejected"
    assert report["attestations"]["examined"][1]["outcome"] == "selected"
    assert report["attestations"]["examined"][4]["outcome"] == "ignored"
    assert len(report["attestations"]["selected"]) == 3
    assert len(report["attestations"]["rejected"]) == 1
    assert report["attestations"]["rejected"][0]["evidence"] == "sbom"
    assert statuses(report)["digest_consistency"] == "PASS"
    assert statuses(report)["freshness"] == "PASS"
    assert "FINAL DECISION: ACCEPT" in out


def test_expired_trivy_report_rejects_using_predicate_metadata(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    stale_vuln = make_statement("vulnerability")
    # scanner.result.CreatedAt remains fresh in the fixture; freshness must use
    # predicate.metadata.scanStartedOn / scanFinishedOn only.
    stale_vuln["predicate"]["metadata"]["scanStartedOn"] = "2026-12-23T10:00:00Z"
    stale_vuln["predicate"]["metadata"]["scanFinishedOn"] = "2026-12-23T10:00:01Z"
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(stale_vuln),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["vulnerability_report"] == "FAIL"
    assert statuses(report)["freshness"] == "FAIL"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"
    assert "too old" in " ".join(report["controls"]["freshness"]["details"])
    rejected = report["attestations"]["rejected"]
    assert len(rejected) == 1
    assert rejected[0]["evidence"] == "vulnerability_report"
    assert any("freshness" in reason for reason in rejected[0]["reasons"])


@pytest.mark.parametrize(
    ("case", "expected_fragment"),
    [
        ("missing_metadata", "metadata is missing"),
        ("missing_started", "scanStartedOn is missing"),
        ("invalid_started", "not a timezone-aware RFC3339 timestamp"),
        ("naive_timestamp", "not a timezone-aware RFC3339 timestamp"),
        ("zero_placeholder", "zero/placeholder timestamp"),
        ("finished_before_started", "precedes scanStartedOn"),
        ("future_timestamp", "in the future"),
        ("exactly_24_hours", "too old"),
    ],
)
def test_trivy_missing_or_invalid_scan_timestamps_reject(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    case: str,
    expected_fragment: str,
) -> None:
    statement = make_statement("vulnerability")
    metadata = statement["predicate"]["metadata"]
    if case == "missing_metadata":
        statement["predicate"].pop("metadata")
    elif case == "missing_started":
        metadata.pop("scanStartedOn")
    elif case == "invalid_started":
        metadata["scanStartedOn"] = "not-a-timestamp"
    elif case == "naive_timestamp":
        metadata["scanStartedOn"] = "2026-12-24T11:59:40"
    elif case == "zero_placeholder":
        metadata["scanStartedOn"] = "0001-01-01T00:00:00Z"
        metadata["scanFinishedOn"] = "0001-01-01T00:00:00Z"
    elif case == "finished_before_started":
        metadata["scanStartedOn"] = "2026-12-24T11:00:00Z"
        metadata["scanFinishedOn"] = "2026-12-24T10:00:00Z"
    elif case == "future_timestamp":
        metadata["scanStartedOn"] = "2026-12-24T16:00:00Z"
        metadata["scanFinishedOn"] = "2026-12-24T16:00:00Z"
    elif case == "exactly_24_hours":
        metadata["scanStartedOn"] = "2026-12-23T15:00:00Z"
        metadata["scanFinishedOn"] = "2026-12-23T15:00:00Z"

    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(statement),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["vulnerability_report"] == "FAIL"
    assert statuses(report)["freshness"] == "FAIL"
    details = " ".join(report["controls"]["freshness"]["details"])
    assert expected_fragment in details


def test_github_head_sha_mismatch_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    run_data = load_fixture("github-run.json")
    run_data["head_sha"] = "0" * 40
    github = FakeGitHub(run_data=run_data)
    code, out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake, github
    )
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["provenance"] == "FAIL"
    assert statuses(report)["github_source_commit"] == "FAIL"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["vulnerability_report"] == "PASS"
    assert report["technical_errors"] == []
    assert "does not match resolvedDependencies gitCommit" in " ".join(
        report["controls"]["github_source_commit"]["details"]
    )
    assert "[FAIL] SLSA provenance" in out
    assert "[FAIL] GitHub source commit" in out


@pytest.mark.parametrize(
    ("label", "github_kwargs"),
    [
        ("network_unavailable", {"exception": urllib.error.URLError("Name or service not known")}),
        (
            "rate_limited",
            {
                "exception": urllib.error.HTTPError(
                    "https://api.github.com/repos/Brizman236/"
                    "internal-container-image-trust-verification/actions/runs/51580239596",
                    403,
                    "API rate limit exceeded",
                    {},
                    None,
                )
            },
        ),
        ("http_500", {"status": 500, "body": b""}),
        ("malformed_json", {"body": b"not-json"}),
    ],
)
def test_github_api_failures_are_errors_and_reject(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    label: str,
    github_kwargs: dict[str, Any],
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    github = FakeGitHub(**github_kwargs)
    code, out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake, github
    )
    assert code == 2, label
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["provenance"] == "ERROR"
    assert statuses(report)["github_source_commit"] == "ERROR"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["freshness"] == "PASS"
    assert report["technical_errors"]
    assert any("GitHub API" in error for error in report["technical_errors"])
    assert "[ERROR] SLSA provenance" in out
    assert "[ERROR] GitHub source commit" in out
    assert "Technical errors:" in out
    assert "FINAL DECISION: REJECT" in out


def test_invalid_yaml_policy_rejects_and_writes_rejection_report(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    bad_policy = tmp_path / "bad-policy.yaml"
    bad_policy.write_text("evidence:\n  sbom: [unterminated\n", encoding="utf-8")
    fake = FakeCosign()
    code, out, err, report_path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake, policy=bad_policy
    )
    assert code == 2
    assert fake.calls == []
    assert "invalid trust policy" in err
    assert "[ERROR] Policy" in out
    assert "FINAL DECISION: REJECT" in out
    assert report is not None
    assert report_path.exists()
    assert report["final_decision"] == "REJECT"
    assert report["controls"]["policy"]["status"] == "ERROR"
    assert report["policy"]["identifier"] is None
    assert report["technical_errors"]


def test_report_write_failure_is_explicit_technical_error_and_never_accept(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()

    def fail_write(_path: Path, _data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(verify, "write_report_atomic", fail_write)
    code, out, _err, report_path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake
    )
    assert code == 2
    assert report is None
    assert not report_path.exists()
    assert "FINAL DECISION: REJECT" in out
    assert "FINAL DECISION: ACCEPT" not in out
    assert "Technical errors:" in out
    assert "report_write" in out
    assert "disk full" in out
    assert "not written" in out


def test_builder_id_is_independent_from_certificate_identity(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    statement = make_statement("provenance")
    statement["predicate"]["runDetails"]["builder"]["id"] = (
        "https://github.com/attacker/repo/.github/workflows/ci.yml@refs/heads/main"
    )
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
        make_bundle(statement),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "PASS"
    assert statuses(report)["certificate_identity"] == "PASS"
    assert statuses(report)["provenance"] == "FAIL"
    assert statuses(report)["github_source_commit"] == "PASS"
    rejected = report["attestations"]["rejected"]
    assert len(rejected) == 1
    assert any("builder.id mismatch" in reason for reason in rejected[0]["reasons"])


def test_resolved_dependencies_matches_authorized_repository_not_first_entry(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    statement = make_statement("provenance")
    dependencies = statement["predicate"]["buildDefinition"]["resolvedDependencies"]
    dependencies.insert(
        0,
        {
            "uri": "git+https://github.com/other-org/other-repo@refs/heads/main",
            "digest": {"gitCommit": "f" * 40},
        },
    )
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
        make_bundle(statement),
    ]
    code, out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake
    )
    assert code == 0
    assert report is not None
    assert report["final_decision"] == "ACCEPT"
    assert statuses(report)["provenance"] == "PASS"
    assert statuses(report)["github_source_commit"] == "PASS"
    assert "FINAL DECISION: ACCEPT" in out


def test_provenance_event_name_is_not_restricted(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    statement = make_statement("provenance")
    statement["predicate"]["buildDefinition"]["internalParameters"]["github"][
        "event_name"
    ] = "push"
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(make_statement("vulnerability")),
        make_bundle(statement),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 0
    assert report is not None
    assert report["final_decision"] == "ACCEPT"


def test_multiple_vulnerability_attestations_select_fresh_candidate(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    stale = make_statement("vulnerability")
    stale["predicate"]["metadata"]["scanStartedOn"] = "2026-12-23T10:00:00Z"
    stale["predicate"]["metadata"]["scanFinishedOn"] = "2026-12-23T10:00:01Z"
    fake = FakeCosign()
    fake.bundles = [
        make_bundle(make_statement("sbom")),
        make_bundle(stale),
        make_bundle(make_statement("vulnerability")),
        make_bundle(make_statement("provenance")),
    ]
    code, _out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 0
    assert report is not None
    assert report["final_decision"] == "ACCEPT"
    selected_vuln = [
        entry
        for entry in report["attestations"]["selected"]
        if entry["evidence"] == "vulnerability_report"
    ]
    assert [entry["candidate_id"] for entry in selected_vuln] == ["attestation-2"]
    assert len(report["attestations"]["rejected"]) == 1
    assert report["attestations"]["rejected"][0]["evidence"] == (
        "vulnerability_report"
    )
    assert statuses(report)["freshness"] == "PASS"


def test_image_cosign_transport_failure_is_error_not_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    fake.image_technical_error = "dial tcp: lookup ghcr.io: no such host"
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 2
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "ERROR"
    assert statuses(report)["certificate_identity"] == "ERROR"
    assert statuses(report)["sbom"] == "PASS"
    assert statuses(report)["provenance"] == "PASS"
    assert report["technical_errors"]
    assert "[ERROR] Signature" in out
    assert "Technical errors:" in out


def test_attestation_download_failure_is_error_and_rejects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.download_error = "dial tcp: lookup ghcr.io: no such host"
    code, out, _err, _path, report = execute_cli(monkeypatch, capsys, tmp_path, fake)
    assert code == 2
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["signature"] == "PASS"
    for name in (
        "sbom",
        "vulnerability_report",
        "provenance",
        "digest_consistency",
        "freshness",
        "github_source_commit",
    ):
        assert statuses(report)[name] == "ERROR"
    assert report["technical_errors"]
    assert "FINAL DECISION: REJECT" in out


def test_attestation_verification_execution_error_is_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.bundles = default_bundles()
    fake.attestation_technical_exception = checks.TechnicalError(
        "command timed out after 90s: cosign verify-blob-attestation"
    )
    code, _out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake
    )
    assert code == 2
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["sbom"] == "ERROR"
    assert statuses(report)["vulnerability_report"] == "ERROR"
    assert statuses(report)["provenance"] == "ERROR"
    assert statuses(report)["github_source_commit"] == "ERROR"
    assert statuses(report)["freshness"] == "ERROR"
    assert report["technical_errors"]


def test_malformed_attestation_output_is_preserved_and_rejected(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.download_raw = "{this is not json}\n"
    code, _out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake
    )
    assert code == 1
    assert report is not None
    assert report["final_decision"] == "REJECT"
    assert statuses(report)["sbom"] == "FAIL"
    assert statuses(report)["vulnerability_report"] == "FAIL"
    assert statuses(report)["provenance"] == "FAIL"
    assert statuses(report)["digest_consistency"] == "FAIL"
    examined = report["attestations"]["examined"]
    assert len(examined) == 1
    assert examined[0]["outcome"] == "rejected"
    rejected = report["attestations"]["rejected"]
    assert len(rejected) == 1
    assert "malformed attestation JSON" in rejected[0]["reasons"][0]


def test_malformed_extra_attestation_does_not_override_valid_evidence(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    fake = FakeCosign()
    fake.download_raw = (
        "garbage\n"
        + "".join(
            json.dumps(bundle, separators=(",", ":")) + "\n"
            for bundle in default_bundles()
        )
    )
    code, _out, _err, _path, report = execute_cli(
        monkeypatch, capsys, tmp_path, fake
    )
    assert code == 0
    assert report is not None
    assert report["final_decision"] == "ACCEPT"
    assert len(report["attestations"]["selected"]) == 3
    assert len(report["attestations"]["rejected"]) == 1


def test_github_request_uses_optional_token_header_without_exposing_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "ghp_unit_test_secret_value"
    monkeypatch.setenv("GITHUB_TOKEN", secret)
    github = FakeGitHub()
    monkeypatch.setattr(checks.urllib.request, "urlopen", github.urlopen)
    data = checks.fetch_github_run(
        "Brizman236", "internal-container-image-trust-verification", "51580239596"
    )
    assert data["head_sha"] == "db4a7a371d2df245aab6967868bf331fe3fbc1c7"
    request = github.requests[0]
    assert request.get_header("Authorization") == f"Bearer {secret}"
    assert request.full_url == (
        "https://api.github.com/repos/Brizman236/"
        "internal-container-image-trust-verification/actions/runs/51580239596"
    )
    assert secret not in checks.clean_reason(
        f"request failed Authorization: Bearer {secret}"
    )
    assert checks.clean_reason(f"leaked {secret}") == "leaked [REDACTED]"


def test_github_api_without_token_omits_authorization_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    github = FakeGitHub()
    monkeypatch.setattr(checks.urllib.request, "urlopen", github.urlopen)
    checks.fetch_github_run(
        "Brizman236", "internal-container-image-trust-verification", "51580239596"
    )
    request = github.requests[0]
    assert request.get_header("Authorization") is None


@pytest.mark.parametrize(
    "mutator",
    [
        lambda data: data.pop("evidence"),
        lambda data: data["cryptographic"].pop("certificate_identity"),
        lambda data: data["freshness"]["applied_on"]["vulnerability_report"].update(
            {"unit": "fortnight"}
        ),
        lambda data: data["decision_policy"].update({"on_error": "accept"}),
        lambda data: data["digest_consistency"].update({"on_mismatch": "warn"}),
        lambda data: data["provenance"]["build_type"].update({"required": "yes"}),
    ],
)
def test_policy_loader_fails_closed_on_invalid_fields(
    tmp_path: Path, mutator: Any
) -> None:
    import yaml

    data = yaml.safe_load(POLICY_PATH.read_text(encoding="utf-8"))
    mutator(data)
    bad = tmp_path / "mutated-policy.yaml"
    bad.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(Exception) as excinfo:
        load_policy(bad)
    assert "PolicyError" in type(excinfo.value).__name__
    assert str(excinfo.value)


def test_existing_policy_file_is_loaded_without_modification() -> None:
    policy = load_policy(POLICY_PATH)
    assert policy.certificate_identity == EXPECTED_IDENTITY
    assert policy.certificate_oidc_issuer == EXPECTED_ISSUER
    assert policy.github_repository_slug == (
        "Brizman236/internal-container-image-trust-verification"
    )
    assert policy.freshness_max_delay == 24
    assert policy.freshness_unit == "hour"
    assert policy.freshness_max_delay_seconds == 86400
    assert policy.evidence["sbom"].predicate_type == "https://cyclonedx.org/bom"
    assert policy.evidence["vulnerability_report"].predicate_type == (
        "https://cosign.sigstore.dev/attestation/vuln/v1"
    )
    assert policy.evidence["provenance"].predicate_type == (
        "https://slsa.dev/provenance/v1"
    )
    target = parse_image_reference(TARGET)
    assert verify.report_filename(target) == REPORT_FILE
