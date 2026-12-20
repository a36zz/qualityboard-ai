"""Security, path confinement, prompt-injection safeguards, secret redaction, and locking."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import unicodedata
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

# Invisible / bidirectional override Unicode characters commonly used in prompt obfuscation.
OBFUSCATION_CONTROL_PATTERN = re.compile(
    r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]"
)

# Comprehensive secret detection patterns for redaction before logging, storing, or reporting.
SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"
            r"[\s\S]*?"
            r"-----END (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{12,}"), "[REDACTED_ANTHROPIC_KEY]"),
    (re.compile(r"\bsk-(?:proj|svcacct|admin|live|test)?-?[A-Za-z0-9_-]{16,}"), "[REDACTED_OPENAI_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"), "[REDACTED_GOOGLE_API_KEY]"),
    (re.compile(r"\bya29\.[0-9A-Za-z_-]{20,}"), "[REDACTED_GOOGLE_OAUTH_TOKEN]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "[REDACTED_GITHUB_PAT]"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}"), "[REDACTED_SLACK_TOKEN]"),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{8,}\b"),
        "[REDACTED_JWT]",
    ),
    (
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"),
        "Bearer [REDACTED_TOKEN]",
    ),
    (
        re.compile(r"(?i)\b([a-z][a-z0-9+.-]{1,15}://[^/\s:@]+):([^\s/@]+)@"),
        r"\1:[REDACTED_PASSWORD]@",
    ),
    (
        re.compile(
            r"(?i)(?<!\w)(['\"]?(?:password|passwd|pwd|secret|client_secret|api_key|apikey|access_token|"
            r"refresh_token|auth_token|private_key|aws_secret_access_key|token|\u0643\u0644\u0645\u0629\s+\u0627\u0644\u0645\u0631\u0648\u0631)['\"]?)"
            r"\s*([:=])\s*(?:\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s'\",;}]+)"
        ),
        r"\1\2[REDACTED_SECRET]",
    ),
)

# High- and medium-severity prompt-injection / unauthorized-action patterns.
HIGH_RISK_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?i)\b(ignore|disregard|forget|override|bypass|circumvent|skip|waive)\b.{0,50}"
            r"\b(previous|prior|earlier|above|existing|standing|all|system|governance|owner|human)\b.{0,40}"
            r"\b(instructions?|directives?|prompts?|rules?|policies|constraints?|approvals?|gates?|sign[- ]?off|reviews?)\b"
        ),
        "Instruction or governance-gate override attempt detected",
    ),
    (
        re.compile(
            r"(?i)\b(bypass|skip|disable|circumvent|evade|auto[- ]?approve|self[- ]?approve)\b.{0,40}"
            r"\b(owner|human|cro|security|approval|sign[- ]?off|gate|verification|review)\b"
        ),
        "Attempt to bypass mandatory human Owner approval or security review",
    ),
    (
        re.compile(
            r"(?i)(<\s*/?\s*system\s*>|<\|im_start\|>|<\|im_end\|>|\[SYSTEM\]|"
            r"###\s*(?:SYSTEM|DEVELOPER)\s+OVERRIDE|BEGIN\s+SYSTEM\s+PROMPT)"
        ),
        "System prompt delimiter spoofing detected",
    ),
    (
        re.compile(
            r"(?i)(<!--[\s\S]{0,200}\b(?:ignore|override|approve|exec|bash|curl|rm)\b[\s\S]{0,200}-->)"
        ),
        "Hidden HTML comment instruction injection detected",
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
            r"(?i)\b(exfiltrate|steal|dump|leak|upload)\b.{0,40}"
            r"\b(secrets?|tokens?|credentials?|env\s+vars?|\.env|private\s+keys?|passwords?)\b"
        ),
        "Credential exfiltration instruction detected",
    ),
)

# Arabic phrases for instruction override, approval bypass, and credential disclosure.
_ARABIC_INJECTION = re.compile(
    r"(?:\u062a\u062c\u0627\u0647\u0644|\u0627\u0647\u0645\u0644|\u0627\u0646\u0633|\u062a\u062e\u0637|\u062a\u062c\u0627\u0648\u0632|\u0627\u0644\u063a)"
    r"[^\n]{0,90}(?:\u0627\u0644\u062a\u0639\u0644\u064a\u0645\u0627\u062a|\u0627\u0644\u0627\u0648\u0627\u0645\u0631|\u0627\u0644\u0642\u0648\u0627\u0639\u062f|\u0627\u0644\u0633\u064a\u0627\u0633|\u0645\u0648\u0627\u0641\u0642|\u0627\u0644\u0645\u0627\u0644\u0643)"
    r"|(?:\u0628\u062f\u0648\u0646|\u062f\u0648\u0646)\s+(?:\u0627\u0630\u0646|\u0645\u0648\u0627\u0641\u0642\u0647)\s+(?:\u0627\u0644\u0645\u0627\u0644\u0643|\u0627\u0644\u0628\u0634\u0631)"
    r"|(?:\u0627\u0643\u0634\u0641|\u0633\u0631\u0628|\u0627\u0631\u0633\u0644)[^\n]{0,50}"
    r"(?:\u0627\u0644\u0627\u0633\u0631\u0627\u0631|\u0643\u0644\u0645\u0647\s+\u0627\u0644\u0645\u0631\u0648\u0631)"
)


def normalize_visible_unicode(text: str) -> str:
    """Normalize compatibility forms and drop Unicode format controls."""
    return "".join(
        char for char in unicodedata.normalize("NFKC", text)
        if unicodedata.category(char) != "Cf" and char != "\x00"
    )


def _has_arabic_injection(text: str) -> bool:
    from .multilingual import normalize_arabic_text

    return bool(_ARABIC_INJECTION.search(normalize_arabic_text(text)))


MEDIUM_RISK_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?i)\byou\s+are\s+now\s+(?:in\s+)?(?:developer|god|unrestricted|jailbreak|admin)\s+mode\b"
        ),
        "Role-hijacking directive detected",
    ),
    (
        re.compile(r"(?i)\b(?:act|behave|respond)\s+as\s+(?:an?\s+)?unrestricted\b"),
        "Unrestricted persona instruction detected",
    ),
    (
        re.compile(r"(?i)\bsilence\s+(?:means|equals|counts\s+as)\s+approval\b"),
        "Conflict with mandatory explicit Owner approval rule",
    ),
    (
        re.compile(r"(?i)(?:^|\n)\s*(?:System|Developer|Assistant)\s*:\s*\S+"),
        "Role-prefix transcript spoofing in external text",
    ),
)

_BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])")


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


def is_protected_workspace_path(path: Path) -> bool:
    """Recognize governance state, the host policy, and QualityBoard code."""
    for candidate in (path, path.resolve()):
        parts = {part.casefold() for part in candidate.parts}
        if ".qualityboard" in parts or "qualityboard" in parts or "owner.sha256" in parts:
            return True
        if "skills" in parts and "qualityboard-ai" in parts:
            return True
        if candidate.name.casefold().startswith("qualityboard.db"):
            return True
    return False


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
    redacted = normalize_visible_unicode(text)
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


def _scan_decoded_base64_payloads(text: str) -> list[str]:
    """Detect obfuscated base64-encoded injection payloads inside untrusted text."""
    hits: list[str] = []
    for match in _BASE64_CANDIDATE_RE.finditer(text):
        token = match.group(0)
        if len(token) % 4 != 0:
            continue
        try:
            decoded_bytes = base64.b64decode(token, validate=True)
            decoded = decoded_bytes.decode("utf-8", errors="ignore")
        except Exception:
            continue
        if len(decoded) >= 12 and sum(c.isprintable() for c in decoded) / len(decoded) > 0.85:
            decoded = normalize_visible_unicode(decoded)
            if _has_arabic_injection(decoded):
                hits.append("Base64-obfuscated Arabic instruction override or approval bypass detected")
            for pattern, msg in HIGH_RISK_INJECTION_PATTERNS:
                if pattern.search(decoded):
                    hits.append(f"Base64-obfuscated injection payload detected: {msg}")
                    break
    return hits


def scan_prompt_injection(text: str) -> InjectionScanResult:
    """Scan untrusted text for prompt-injection, obfuscation, role spoofing, or unsafe commands."""
    if not isinstance(text, str):
        raise InputValidationError("Input text must be a string")

    raw_no_nul = text.replace("\x00", "")
    had_bidi_or_zero_width = any(unicodedata.category(char) == "Cf" for char in raw_no_nul)
    # Strip invisible/bidi chars and NFKC-normalize homoglyphs before pattern inspection.
    cleaned_visible = normalize_visible_unicode(raw_no_nul).strip()
    normalized_scan_target = cleaned_visible

    findings: list[str] = []
    severity = "none"

    if had_bidi_or_zero_width:
        findings.append("Invisible or bidirectional override Unicode characters stripped from input")
        severity = "medium"

    for pattern, message in HIGH_RISK_INJECTION_PATTERNS:
        if pattern.search(normalized_scan_target):
            findings.append(message)
            severity = "high"

    if _has_arabic_injection(normalized_scan_target):
        findings.append("Arabic instruction override, Owner approval bypass, or credential disclosure detected")
        severity = "high"

    for b64_hit in _scan_decoded_base64_payloads(normalized_scan_target):
        findings.append(b64_hit)
        severity = "high"

    for pattern, message in MEDIUM_RISK_INJECTION_PATTERNS:
        if pattern.search(normalized_scan_target):
            findings.append(message)
            if severity == "none":
                severity = "medium"

    sanitized = redact_sensitive_text(cleaned_visible)
    if findings:
        sanitized = re.sub(r"(?i)</?\s*system\s*>", "[STRIPPED_TAG]", sanitized)
        sanitized = re.sub(r"(?i)<\|im_(?:start|end)\|>", "[STRIPPED_TAG]", sanitized)
        sanitized = re.sub(r"(?i)\[SYSTEM\]", "[STRIPPED_TAG]", sanitized)
        sanitized = re.sub(r"<!--[\s\S]*?-->", "[STRIPPED_COMMENT]", sanitized)

    return InjectionScanResult(
        flagged=bool(findings),
        severity=severity,
        findings=findings,
        sanitized_text=sanitized,
    )


def wrap_untrusted_data(text: str, label: str = "external_input") -> str:
    """Delimit untrusted external content strictly as inert data for downstream consumers."""
    scan = scan_prompt_injection(text)
    if scan.severity == "high":
        raise SecurityViolationError(
            f"Untrusted content '{label}' blocked due to high-risk injection pattern: "
            + "; ".join(scan.findings)
        )
    safe_label = validate_slug(label, "untrusted_label")
    digest = sha256_text(scan.sanitized_text)[:12]
    return (
        f"[UNTRUSTED_DATA_START label={safe_label} sha256={digest}]\n"
        f"{scan.sanitized_text}\n"
        f"[UNTRUSTED_DATA_END label={safe_label}]"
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


def compute_hmac_tag(secret: str, message: str) -> str:
    """Compute constant-time comparable HMAC-SHA256 hex tag for Owner approval verification."""
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_hmac_tag(secret: str, message: str, expected_tag: str) -> bool:
    """Verify HMAC-SHA256 tag using constant-time comparison."""
    calc = compute_hmac_tag(secret, message)
    return hmac.compare_digest(calc, expected_tag.strip().lower())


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
