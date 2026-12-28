#!/usr/bin/env python3
"""Local, independent container image trust verification CLI.

The engine verifies evidence already published in a registry; it never builds
images, runs scans, modifies signatures or attestations, or contacts Kubernetes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    _REPO_ROOT = Path(__file__).resolve().parents[2]
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))

from security.verifier import checks
from security.verifier.evidence import (
    EvidenceError,
    clean_reason,
    format_utc,
    parse_image_reference,
    report_filename,
)
from security.verifier.policy import PolicyError, load_policy

VERIFIER_NAME = "container-image-trust-verifier"
VERIFIER_VERSION = "1.0.0"
POLICY_RELATIVE_PATH = Path("security/config/trust/trust-policy.yaml")
REPORTS_RELATIVE_PATH = Path("security/reports/verification")

CONTROL_ORDER = (
    ("signature", "Signature"),
    ("certificate_identity", "Certificate identity"),
    ("certificate_oidc_issuer", "OIDC issuer"),
    ("sbom", "SBOM"),
    ("vulnerability_report", "Vulnerability report"),
    ("provenance", "SLSA provenance"),
    ("digest_consistency", "Digest consistency"),
    ("freshness", "Freshness"),
    ("github_source_commit", "GitHub source commit"),
)


class ReportWriteError(Exception):
    """Raised when the verification report cannot be written atomically."""


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_policy_path() -> Path:
    return repo_root() / POLICY_RELATIVE_PATH


def default_reports_dir() -> Path:
    return repo_root() / REPORTS_RELATIVE_PATH


def write_report_atomic(path: Path, data: dict[str, Any]) -> None:
    """Write JSON to a temporary sibling file, fsync it and atomically replace."""

    temp_path: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        fd, temp_path = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
        temp_path = None
    except Exception as exc:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
        raise ReportWriteError(f"failed to write report {path}: {exc}") from exc


def build_report(
    target: Any,
    now: datetime,
    policy_info: dict[str, Any],
    evaluation: checks.Evaluation | None,
    decision: str,
    controls_override: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if evaluation is not None:
        ordered_controls: dict[str, Any] = {}
        for name, _ in CONTROL_ORDER:
            if name in evaluation.controls:
                ordered_controls[name] = evaluation.controls[name].to_dict()
        for name, control in evaluation.controls.items():
            if name not in ordered_controls:
                ordered_controls[name] = control.to_dict()
        controls = ordered_controls
        examined = evaluation.examined
        selected = evaluation.selected
        rejected = evaluation.rejected
        technical_errors = list(evaluation.technical_errors)
    else:
        controls = controls_override or {}
        examined = []
        selected = []
        rejected = []
        technical_errors = []
    return {
        "report_version": 1,
        "verifier": {"name": VERIFIER_NAME, "version": VERIFIER_VERSION},
        "verification_timestamp": format_utc(now),
        "target": {
            "image": target.raw,
            "reference": target.canonical,
            "repository": target.repository,
            "digest": target.digest,
        },
        "policy": policy_info,
        "attestations": {
            "examined": examined,
            "selected": selected,
            "rejected": rejected,
        },
        "controls": controls,
        "technical_errors": technical_errors,
        "final_decision": decision,
    }


def _control_line(label: str, status: str, details: list[str]) -> str:
    detail_text = "; ".join(details) if details else ""
    if detail_text:
        return f"[{status}] {label}: {detail_text}"
    return f"[{status}] {label}"


def print_summary(
    target: Any,
    evaluation: checks.Evaluation,
    decision: str,
    report_path: Path,
    report_error: str | None = None,
) -> None:
    print(f"Image: {target.raw}")
    for name, label in CONTROL_ORDER:
        control = evaluation.controls.get(name)
        if control is None:
            print(_control_line(label, checks.ERROR, ["control result unavailable"]))
            continue
        print(_control_line(label, control.status, control.details))
    if decision == "REJECT":
        failing = [
            (name, label, evaluation.controls[name])
            for name, label in CONTROL_ORDER
            if name in evaluation.controls and evaluation.controls[name].status != checks.PASS
        ]
        if failing:
            print("Failed or errored controls:")
            for _, label, control in failing:
                details = "; ".join(control.details) if control.details else "no detail"
                print(f"- {label} [{control.status}]: {details}")
        if evaluation.technical_errors:
            print("Technical errors:")
            for error in evaluation.technical_errors:
                print(f"- {clean_reason(error)}")
    print(f"FINAL DECISION: {decision}")
    if report_error:
        print(f"Report: {report_path} (not written: {clean_reason(report_error)})")
    else:
        print(f"Report: {report_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verify.py",
        description=(
            "Independently verify the trust evidence of a sha256-pinned container image "
            "already published in an OCI registry."
        ),
    )
    parser.add_argument(
        "--image",
        required=True,
        help="Immutable image reference: <repository>@sha256:<64 hex characters>",
    )
    parser.add_argument(
        "--policy",
        default=None,
        help=(
            "Trust policy YAML path (default: "
            "security/config/trust/trust-policy.yaml relative to the repository)"
        ),
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    reports_dir: Path | None = None,
    now: datetime | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    current_time = now if now is not None else checks.utc_now()
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        current_time = current_time.replace(tzinfo=UTC)
    current_time = current_time.astimezone(UTC)
    reports_root = Path(reports_dir) if reports_dir is not None else default_reports_dir()

    try:
        target = parse_image_reference(args.image)
    except EvidenceError as exc:
        print(f"Error: {clean_reason(str(exc))}", file=sys.stderr)
        print("FINAL DECISION: REJECT")
        return 2

    policy_path = (
        Path(args.policy).expanduser() if args.policy is not None else default_policy_path()
    )
    report_path = reports_root / report_filename(target)
    try:
        policy = load_policy(policy_path)
    except PolicyError as exc:
        reason = clean_reason(str(exc))
        print(f"Error: invalid trust policy: {reason}", file=sys.stderr)
        report_data = build_report(
            target,
            current_time,
            {"path": str(policy_path.resolve()), "identifier": None},
            None,
            "REJECT",
            controls_override={"policy": {"status": checks.ERROR, "details": [reason]}},
        )
        report_data["technical_errors"] = [f"policy: {reason}"]
        report_error: str | None = None
        try:
            write_report_atomic(report_path, report_data)
        except Exception as write_exc:
            report_error = clean_reason(str(write_exc))
        print(f"Image: {target.raw}")
        print(f"[ERROR] Policy: {reason}")
        print("FINAL DECISION: REJECT")
        if report_error:
            print(f"Report: {report_path} (not written: {report_error})")
        else:
            print(f"Report: {report_path}")
        return 2

    try:
        evaluation = checks.evaluate_image(target, policy, current_time)
    except Exception as exc:  # fail closed on any unexpected verifier error
        reason = clean_reason(str(exc))
        evaluation = checks.Evaluation(
            controls={},
            examined=[],
            selected=[],
            rejected=[],
            technical_errors=[f"evaluation: {reason}"],
        )
    for name, _ in CONTROL_ORDER:
        if name not in evaluation.controls:
            evaluation.controls[name] = checks.ControlResult(
                name, checks.ERROR, ["control result unavailable"]
            )
            message = f"{name}: control result unavailable"
            if message not in evaluation.technical_errors:
                evaluation.technical_errors.append(message)

    any_non_pass = any(
        control.status != checks.PASS for control in evaluation.controls.values()
    )
    has_error = any(
        control.status == checks.ERROR for control in evaluation.controls.values()
    )
    decision = "REJECT" if any_non_pass else "ACCEPT"
    exit_code = 0 if decision == "ACCEPT" else (2 if has_error else 1)

    policy_info = {"path": str(policy.path), "identifier": policy.identifier}
    report_data = build_report(target, current_time, policy_info, evaluation, decision)
    report_error = None
    try:
        write_report_atomic(report_path, report_data)
    except Exception as exc:
        report_error = clean_reason(str(exc))
        evaluation.technical_errors.append(f"report_write: {report_error}")
        decision = "REJECT"
        exit_code = 2

    print_summary(target, evaluation, decision, report_path, report_error)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
