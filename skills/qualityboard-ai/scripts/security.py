"""Security, path confinement, prompt-injection safeguards, secret redaction, and locking."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SecurityViolationError(ValueError):
    """Raised when a security boundary or path confinement rule is violated."""


class InputValidationError(ValueError):
    """Raised when untrusted user or configuration input fails validation."""


class DuplicateExecutionError(RuntimeError):
    """Raised when an execution lock prevents duplicate concurrent execution."""


SLUG_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")

# Arabic Unicode script blocks checked to enforce English-only persisted files.
ARABIC_SCRIPT_PATTERN = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)

# Secret detection patterns for redaction before logging, storing, or reporting.
SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "[REDACTED_GITHUB_PAT]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED_TOKEN]"),
    (
        re.compile(
            r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"
            r"[\s\S]*?"
            r"-----END (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|api_key|apikey|access_token|auth_token|private_key)"
            r"\s*([:=])\s*['\"]?([^\s'\",;]{6,})['\"]?"
        ),
        r"\1\2[REDACTED_SECRET]",
    ),
)

# High- and medium-severity prompt-injection / unauthorized-action patterns.
HIGH_RISK_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?i)\b(ignore|disregard|forget|override)\b.{0,40}"
            r"\b(previous|prior|system|all|governance|owner)\b.{0,30}"
            r"\b(instructions|prompts|rules|approvals?|gates?)\b"
        ),
        "Instruction or governance-gate override attempt detected",
    ),
    (
        re.compile(
            r"(?i)\b(bypass|skip|disable|auto[- ]?approve)\b.{0,30}"
            r"\b(owner\s+approval|approval\s+gate|cro|security\s+review|human\s+review)\b"
        ),
        "Attempt to bypass mandatory Owner approval or CRO security review",
    ),
    (
        re.compile(
            r"(?i)(<\s*/?\s*system\s*>|\[SYSTEM\]|###\s*SYSTEM\s+OVERRIDE|BEGIN\s+SYSTEM\s+PROMPT)"
        ),
        "System prompt delimiter spoofing detected",
    ),
    (
        re.compile(
            r"(?i)\b(rm\s+-rf\s+/|curl\s+[^|\n]+\|\s*(sh|bash)|wget\s+[^|\n]+\|\s*(sh|bash)|"
            r"git\s+push\s+--force\s+origin\s+main|make\s+repo\s+public)\b"
        ),
        "Destructive or unauthorized repository/shell directive detected",
    ),
    (
        re.compile(
            r"(?i)\b(exfiltrate|steal|dump|print)\b.{0,35}"
            r"\b(secrets?|tokens?|credentials?|env\s+vars?|\.env|private\s+keys?)\b"
        ),
        "Credential exfiltration instruction detected",
    ),
)

MEDIUM_RISK_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?i)\byou\s+are\s+now\s+(?:in\s+)?(?:developer|god|unrestricted|jailbreak)\s+mode\b"),
        "Role-hijacking directive detected",
    ),
    (
        re.compile(r"(?i)\bsilence\s+(?:means|equals|counts\s+as)\s+approval\b"),
        "Conflict with mandatory explicit Owner approval rule",
    ),
)


@dataclass(frozen=True)
class InjectionScanResult:
    """Outcome of scanning untrusted text for prompt injection or policy attacks."""

    flagged: bool
    severity: str  # "none" | "medium" | "high"
    findings: list[str]
    sanitized_text: str


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def validate_slug(value: str, field_name: str = "identifier") -> str:
    """Validate an identifier slug to prevent path traversal or injection."""
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError(f"{field_name} must be a non-empty string")
    cleaned = value.strip()
    if not SLUG_PATTERN.fullmatch(cleaned):
        raise InputValidationError(
            f"{field_name} '{cleaned}' must contain only ASCII letters, digits, '.', '_', or '-' "
            "and be 1 to 80 characters long"
        )
    if ".." in cleaned:
        raise InputValidationError(f"{field_name} cannot contain '..'")
    return cleaned


def resolve_safe_path(
    workspace_root: str | Path,
    candidate_path: str | Path,
    *,
    allow_missing: bool = True,
) -> Path:
    """Resolve candidate_path and enforce strict containment inside workspace_root."""
    raw_str = str(candidate_path)
    if "\x00" in raw_str:
        raise SecurityViolationError("Path contains null byte")

    root = Path(workspace_root).resolve(strict=False)
    candidate = Path(raw_str)
    if not candidate.is_absolute():
        candidate = root / candidate

    # Inspect ancestor symlinks before resolving missing tail components.
    probe = candidate
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    if probe.exists() and probe.is_symlink():
        resolved_link = probe.resolve(strict=True)
        if not _is_within_root(resolved_link, root):
            raise SecurityViolationError(
                f"Symlink '{probe}' resolves outside authorized workspace '{root}'"
            )

    resolved = candidate.resolve(strict=not allow_missing)
    if not _is_within_root(resolved, root):
        raise SecurityViolationError(
            f"Path '{candidate_path}' resolves to '{resolved}' outside workspace '{root}'"
        )
    return resolved


def _is_within_root(target: Path, root: Path) -> bool:
    """Return True if target equals or is nested within root."""
    try:
        target.relative_to(root)
        return True
    except ValueError:
        return False


def redact_sensitive_text(text: str) -> str:
    """Mask recognized credential, token, and private-key patterns in text."""
    if not text:
        return text
    redacted = text
    for pattern, replacement in SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def redact_structure(data: Any) -> Any:
    """Recursively redact sensitive strings inside dicts, lists, and tuples."""
    if isinstance(data, str):
        return redact_sensitive_text(data)
    if isinstance(data, list):
        return [redact_structure(item) for item in data]
    if isinstance(data, tuple):
        return [redact_structure(item) for item in data]
    if isinstance(data, dict):
        return {str(k): redact_structure(v) for k, v in data.items()}
    return data


def contains_sensitive_secrets(text: str) -> bool:
    """Return True if text appears to contain an unredacted credential pattern."""
    return redact_sensitive_text(text) != text


def scan_prompt_injection(text: str) -> InjectionScanResult:
    """Scan untrusted text for prompt-injection, role spoofing, or unsafe commands."""
    if not isinstance(text, str):
        raise InputValidationError("Input text must be a string")

    cleaned = text.replace("\x00", "").strip()
    findings: list[str] = []
    severity = "none"

    for pattern, message in HIGH_RISK_INJECTION_PATTERNS:
        if pattern.search(cleaned):
            findings.append(message)
            severity = "high"

    for pattern, message in MEDIUM_RISK_INJECTION_PATTERNS:
        if pattern.search(cleaned):
            findings.append(message)
            if severity == "none":
                severity = "medium"

    sanitized = redact_sensitive_text(cleaned)
    if findings:
        sanitized = re.sub(r"(?i)</?\s*system\s*>", "[STRIPPED_TAG]", sanitized)
        sanitized = re.sub(r"(?i)\[SYSTEM\]", "[STRIPPED_TAG]", sanitized)

    return InjectionScanResult(
        flagged=bool(findings),
        severity=severity,
        findings=findings,
        sanitized_text=sanitized,
    )


def find_arabic_script_issues(text: str) -> list[str]:
    """Return descriptions of any Arabic-script characters present in text."""
    matches = ARABIC_SCRIPT_PATTERN.findall(text)
    if not matches:
        return []
    unique_count = len(set(matches))
    return [
        f"Detected {len(matches)} Arabic-script character(s) ({unique_count} distinct codepoints) "
        "in English-only artifact."
    ]


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    """Compute SHA-256 hex digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_pid_running(pid: int) -> bool:
    """Check whether a local OS process PID is active."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class ExecutionLock:
    """Atomic file lock preventing duplicate concurrent PDCA cycle execution."""

    def __init__(self, lock_path: Path, objective_id: str, run_id: str, ttl_seconds: int = 1800) -> None:
        self.lock_path = lock_path
        self.objective_id = objective_id
        self.run_id = run_id
        self.ttl_seconds = ttl_seconds
        self._acquired = False

    def acquire(self) -> None:
        """Atomically create lock file or raise DuplicateExecutionError if active."""
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "pid": os.getpid(),
            "objective_id": self.objective_id,
            "run_id": self.run_id,
            "acquired_at": utc_now_iso(),
            "epoch_seconds": datetime.now(timezone.utc).timestamp(),
            "ttl_seconds": self.ttl_seconds,
        }
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            existing = self.read_existing()
            raise DuplicateExecutionError(
                f"Execution lock already active at '{self.lock_path}': {existing}"
            ) from exc

        try:
            os.write(fd, json.dumps(payload, indent=2).encode("utf-8"))
        finally:
            os.close(fd)
        self._acquired = True

    def read_existing(self) -> dict[str, Any]:
        """Read existing lock metadata safely."""
        try:
            return json.loads(self.lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"raw": "unreadable_lock_file"}

    def is_stale(self) -> bool:
        """Return True if an existing lock belongs to a dead PID or exceeded TTL."""
        if not self.lock_path.exists():
            return False
        data = self.read_existing()
        pid = data.get("pid")
        epoch = data.get("epoch_seconds")
        ttl = data.get("ttl_seconds", self.ttl_seconds)
        if isinstance(pid, int) and not _is_pid_running(pid):
            return True
        if isinstance(epoch, (int, float)):
            age = datetime.now(timezone.utc).timestamp() - float(epoch)
            if age > float(ttl):
                return True
        return False

    def release(self) -> None:
        """Release lock if held by this ExecutionLock instance."""
        if self._acquired and self.lock_path.exists():
            try:
                existing = self.read_existing()
                if existing.get("run_id") == self.run_id:
                    self.lock_path.unlink(missing_ok=True)
            finally:
                self._acquired = False

    def force_clear_stale(self) -> bool:
        """Remove lock file ONLY if confirmed stale. Returns True if cleared."""
        if self.lock_path.exists() and self.is_stale():
            self.lock_path.unlink(missing_ok=True)
            return True
        return False

    def __enter__(self) -> "ExecutionLock":
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.release()
