"""Load and validate the declarative container image trust policy.

The YAML file owns the authorized values and required flags.  This module only
validates types/structure and exposes them to the verifier; it never hard-codes
policy values other than the supported schema/decision semantics.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class PolicyError(Exception):
    """Raised when the trust policy is missing, unreadable or invalid."""


@dataclass(frozen=True)
class EvidenceRule:
    key: str
    required: bool
    predicate_type: str


@dataclass(frozen=True)
class ProvenanceRule:
    required: bool
    value: str | None = None


@dataclass(frozen=True)
class TrustPolicy:
    evidence: dict[str, EvidenceRule]
    certificate_identity: str
    certificate_oidc_issuer: str
    signature_required: bool
    provenance: dict[str, ProvenanceRule]
    github_owner: str
    github_repo: str
    digest_consistency_required: bool
    freshness_required: bool
    freshness_max_delay: float
    freshness_unit: str
    freshness_max_delay_seconds: float
    path: Path
    identifier: str

    @property
    def github_repository_slug(self) -> str:
        return f"{self.github_owner}/{self.github_repo}"


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader variant that rejects ambiguous duplicate mapping keys."""


def _construct_unique_mapping(loader: _UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False):
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise PolicyError(f"unhashable YAML mapping key: {key!r}") from exc
        if duplicate:
            raise PolicyError(f"duplicate YAML mapping key: {key!r}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)

_UNIT_SECONDS = {
    "second": 1.0,
    "seconds": 1.0,
    "minute": 60.0,
    "minutes": 60.0,
    "hour": 3600.0,
    "hours": 3600.0,
    "day": 86400.0,
    "days": 86400.0,
}
_GITHUB_REPOSITORY_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$"
)
_PROVENANCE_VALUE_FIELDS = (
    "build_type",
    "workflow_ref",
    "workflow_repository",
    "workflow_path",
    "builder_id",
)


def _mapping(parent: dict[str, Any], key: str, where: str) -> dict[str, Any]:
    value = parent.get(key)
    if not isinstance(value, dict):
        raise PolicyError(f"missing or invalid mapping: {where}.{key}")
    return value


def _non_empty_string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PolicyError(f"missing or invalid non-empty string: {where}")
    return value


def _strict_bool(value: Any, where: str) -> bool:
    if type(value) is not bool:
        raise PolicyError(f"missing or invalid boolean: {where}")
    return value


def load_policy(path: str | Path) -> TrustPolicy:
    """Read, validate and return the trust policy from *path*."""

    policy_path = Path(path).expanduser().resolve()
    try:
        raw = policy_path.read_bytes()
    except OSError as exc:
        raise PolicyError(f"cannot read policy file {policy_path}: {exc}") from exc
    identifier = "sha256:" + hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PolicyError(f"policy file is not valid UTF-8: {policy_path}") from exc
    try:
        data = yaml.load(text, Loader=_UniqueKeyLoader)
    except PolicyError:
        raise
    except yaml.YAMLError as exc:
        raise PolicyError(f"invalid YAML policy {policy_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise PolicyError("policy root must be a YAML mapping")

    evidence_section = _mapping(data, "evidence", "policy")
    evidence: dict[str, EvidenceRule] = {}
    for key in ("sbom", "vulnerability_report", "provenance"):
        entry = _mapping(evidence_section, key, "evidence")
        required = _strict_bool(entry.get("required"), f"evidence.{key}.required")
        predicate_type = _non_empty_string(
            entry.get("predicate_type"), f"evidence.{key}.predicate_type"
        )
        evidence[key] = EvidenceRule(key, required, predicate_type)

    crypto = _mapping(data, "cryptographic", "policy")
    certificate_identity = _non_empty_string(
        crypto.get("certificate_identity"), "cryptographic.certificate_identity"
    )
    certificate_oidc_issuer = _non_empty_string(
        crypto.get("certificate_oidc_issuer"), "cryptographic.certificate_oidc_issuer"
    )
    signature_required = _strict_bool(
        crypto.get("signature_required"), "cryptographic.signature_required"
    )

    prov_section = _mapping(data, "provenance", "policy")
    provenance: dict[str, ProvenanceRule] = {}
    for field in _PROVENANCE_VALUE_FIELDS:
        entry = _mapping(prov_section, field, "provenance")
        required = _strict_bool(entry.get("required"), f"provenance.{field}.required")
        value = _non_empty_string(entry.get("value"), f"provenance.{field}.value")
        provenance[field] = ProvenanceRule(required, value)
    commit_entry = _mapping(prov_section, "commit_digest", "provenance")
    provenance["commit_digest"] = ProvenanceRule(
        _strict_bool(commit_entry.get("required"), "provenance.commit_digest.required"),
        None,
    )
    workflow_repository = provenance["workflow_repository"].value or ""
    github_match = _GITHUB_REPOSITORY_RE.fullmatch(workflow_repository)
    if not github_match:
        raise PolicyError(
            "provenance.workflow_repository must be of the form "
            "https://github.com/<owner>/<repo>"
        )
    github_owner, github_repo = github_match.groups()

    digest_section = _mapping(data, "digest_consistency", "policy")
    digest_consistency_required = _strict_bool(
        digest_section.get("required"), "digest_consistency.required"
    )
    if digest_section.get("comparison") != "exact_match":
        raise PolicyError("digest_consistency.comparison must be 'exact_match'")
    if digest_section.get("on_mismatch") != "reject":
        raise PolicyError("digest_consistency.on_mismatch must be 'reject'")

    freshness = _mapping(data, "freshness", "policy")
    freshness_required = _strict_bool(freshness.get("required"), "freshness.required")
    applied_on = _mapping(freshness, "applied_on", "freshness")
    unsupported_targets = set(applied_on) - {"vulnerability_report"}
    if unsupported_targets:
        raise PolicyError(
            "unsupported freshness.applied_on target(s): "
            + ", ".join(sorted(str(item) for item in unsupported_targets))
        )
    vuln_freshness = _mapping(applied_on, "vulnerability_report", "freshness.applied_on")
    max_delay = vuln_freshness.get("max_delay")
    if (
        isinstance(max_delay, bool)
        or not isinstance(max_delay, (int, float))
        or not math.isfinite(float(max_delay))
        or float(max_delay) <= 0
    ):
        raise PolicyError("freshness.vulnerability_report.max_delay must be a positive number")
    unit = _non_empty_string(
        vuln_freshness.get("unit"), "freshness.vulnerability_report.unit"
    )
    if unit not in _UNIT_SECONDS:
        raise PolicyError(f"unsupported freshness unit: {unit!r}")
    max_delay_seconds = float(max_delay) * _UNIT_SECONDS[unit]
    if not math.isfinite(max_delay_seconds) or max_delay_seconds <= 0:
        raise PolicyError("invalid freshness duration")

    decision = _mapping(data, "decision_policy", "policy")
    expected_decision = {
        "evaluation_mode": "all_required",
        "on_failure": "reject",
        "on_error": "reject",
        "acceptance_status": "accept",
        "rejection_status": "reject",
    }
    for key, expected in expected_decision.items():
        if decision.get(key) != expected:
            raise PolicyError(
                f"unsupported decision_policy.{key}: {decision.get(key)!r}; "
                f"expected {expected!r}"
            )

    return TrustPolicy(
        evidence=evidence,
        certificate_identity=certificate_identity,
        certificate_oidc_issuer=certificate_oidc_issuer,
        signature_required=signature_required,
        provenance=provenance,
        github_owner=github_owner,
        github_repo=github_repo,
        digest_consistency_required=digest_consistency_required,
        freshness_required=freshness_required,
        freshness_max_delay=float(max_delay),
        freshness_unit=unit,
        freshness_max_delay_seconds=max_delay_seconds,
        path=policy_path,
        identifier=identifier,
    )
