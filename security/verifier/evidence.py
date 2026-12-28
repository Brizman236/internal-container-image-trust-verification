"""Image reference, attestation and timestamp parsing helpers.

Nothing in this module trusts decoded attestation content for a security
decision; callers must first obtain cryptographic verification through Cosign.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


class EvidenceError(ValueError):
    """Raised for malformed image references, bundles, statements or dates."""


_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_REPOSITORY_RE = re.compile(
    r"^[a-z0-9]+(?:[._-][a-z0-9]+)*(?::[0-9]+)?"
    r"(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*$"
)
_TAG_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_RFC3339_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})[Tt](?P<time>\d{2}:\d{2}:\d{2})"
    r"(?:\.(?P<frac>\d{1,9}))?(?P<tz>[Zz]|[+-]\d{2}:\d{2})$"
)


@dataclass(frozen=True)
class ImageReference:
    raw: str
    repository: str
    digest: str
    digest_hex: str

    @property
    def canonical(self) -> str:
        return f"{self.repository}@{self.digest}"

    @property
    def service_name(self) -> str:
        return self.repository.rsplit("/", 1)[-1]


def parse_image_reference(raw: str) -> ImageReference:
    """Parse an image reference that must be pinned by a sha256 digest."""

    if not isinstance(raw, str) or not raw.strip():
        raise EvidenceError("image reference must be a non-empty string")
    value = raw.strip()
    if any(char.isspace() for char in value) or "://" in value:
        raise EvidenceError("image reference contains whitespace or a URL scheme")
    if value.count("@") != 1:
        raise EvidenceError(
            "image reference must be pinned with exactly one @sha256:<digest>; "
            "tag-only references are rejected"
        )
    name_part, digest_part = value.split("@", 1)
    if not name_part:
        raise EvidenceError("image repository is missing")
    if ":" not in digest_part:
        raise EvidenceError("image digest must include an algorithm, e.g. sha256:<hex>")
    algorithm, digest_hex = digest_part.split(":", 1)
    if algorithm != "sha256":
        raise EvidenceError("only immutable sha256 image digests are accepted")
    if not _SHA256_HEX_RE.fullmatch(digest_hex):
        raise EvidenceError("invalid sha256 digest: expected 64 hexadecimal characters")
    digest_hex = digest_hex.lower()

    last_slash = name_part.rfind("/")
    last_colon = name_part.rfind(":")
    if last_colon > last_slash:
        tag = name_part[last_colon + 1 :]
        repository = name_part[:last_colon]
        if not _TAG_RE.fullmatch(tag):
            raise EvidenceError("invalid image tag")
    else:
        repository = name_part

    if (
        not repository
        or "//" in repository
        or repository.startswith("/")
        or repository.endswith("/")
    ):
        raise EvidenceError("invalid image repository name")
    if not _REPOSITORY_RE.fullmatch(repository):
        raise EvidenceError("invalid image repository name (expected lowercase OCI reference)")

    digest = f"sha256:{digest_hex}"
    return ImageReference(
        raw=value,
        repository=repository,
        digest=digest,
        digest_hex=digest_hex,
    )


def report_filename(image: ImageReference) -> str:
    service = re.sub(r"[^A-Za-z0-9._-]", "_", image.service_name) or "image"
    return f"{service}-{image.digest_hex[:12]}.json"


def parse_rfc3339_utc(value: Any, field: str) -> datetime:
    """Parse a timezone-aware RFC3339 timestamp and normalize it to UTC."""

    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(f"{field} is missing or not a string")
    match = _RFC3339_RE.fullmatch(value.strip())
    if match is None:
        raise EvidenceError(f"{field} is not a timezone-aware RFC3339 timestamp: {value!r}")
    fraction = match.group("frac")
    normalized = f"{match.group('date')}T{match.group('time')}"
    if fraction:
        normalized += "." + fraction[:6].ljust(6, "0")
    zone = match.group("tz")
    normalized += "+00:00" if zone in ("Z", "z") else zone
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise EvidenceError(f"{field} is not a valid timestamp: {value!r}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EvidenceError(f"{field} must include a timezone offset or Z")
    parsed_utc = parsed.astimezone(UTC)
    if parsed_utc.year <= 1:
        raise EvidenceError(f"{field} uses a zero/placeholder timestamp")
    return parsed_utc


def format_utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise EvidenceError("timestamp must be timezone-aware")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _decode_envelope_payload(bundle: Any) -> dict[str, Any]:
    if not isinstance(bundle, dict):
        raise EvidenceError("attestation bundle is not a JSON object")
    envelope = bundle.get("dsseEnvelope")
    if not isinstance(envelope, dict):
        raise EvidenceError("attestation bundle has no dsseEnvelope object")
    payload = envelope.get("payload")
    if not isinstance(payload, str) or not payload:
        raise EvidenceError("DSSE envelope has no payload")
    try:
        decoded = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise EvidenceError("DSSE payload is not valid base64") from exc
    try:
        statement = json.loads(decoded.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceError("DSSE payload is not valid JSON") from exc
    if not isinstance(statement, dict):
        raise EvidenceError("DSSE statement is not a JSON object")
    return statement


def extract_claimed_predicate_type(bundle: Any) -> str:
    """Read the *unverified* claimed predicate type only to route verification."""

    statement = _decode_envelope_payload(bundle)
    predicate_type = statement.get("predicateType")
    if not isinstance(predicate_type, str) or not predicate_type:
        raise EvidenceError("DSSE statement has no predicateType")
    return predicate_type


def decode_verified_statement(bundle: Any) -> dict[str, Any]:
    """Decode a statement after Cosign verified the bundle cryptographically."""

    return _decode_envelope_payload(bundle)


def redact_secrets(text: str) -> str:
    redacted = text
    for env_name in ("GITHUB_TOKEN", "GH_TOKEN"):
        secret = os.environ.get(env_name)
        if secret:
            redacted = redacted.replace(secret, "[REDACTED]")
    redacted = re.sub(
        r"(?i)(authorization\s*[:=]\s*bearer\s+)\S+", r"\1[REDACTED]", redacted
    )
    redacted = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]", redacted)
    return redacted


def clean_reason(text: Any, max_length: int = 400) -> str:
    """Return a concise, single-line and secret-redacted diagnostic string."""

    cleaned = redact_secrets(str(text or ""))
    lines = [" ".join(line.split()) for line in cleaned.splitlines() if line.strip()]
    reason = " | ".join(lines[:2]) if lines else "unknown error"
    if len(reason) > max_length:
        reason = reason[: max_length - 3] + "..."
    return reason
