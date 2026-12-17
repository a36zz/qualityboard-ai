#!/usr/bin/env python3
"""Deterministic release ZIP packager for QualityBoard AI v1.0.0."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

INCLUDE_ROOT_FILES = (
    "README.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "COPYRIGHT.md",
    "COMMERCIAL-LICENSING.md",
    "THIRD-PARTY-NOTICES.md",
    "LICENSE",
    ".gitignore",
)

INCLUDE_DIRS = (
    "skills",
    "installers",
    "examples",
    "docs",
    "tests",
)

EXCLUDED_NAMES = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".demo_output",
    "runtime_state",
    ".qualityboard",
    ".DS_Store",
    "Thumbs.db",
}

EXCLUDED_SUFFIXES = (".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3", ".lock", ".log")


def build_release_zip(output_zip: str | Path, version: str = "1.0.0") -> dict[str, object]:
    """Create a reproducible release archive excluding runtime state and cache files."""
    out_path = Path(output_zip).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    archive_prefix = f"qualityboard-ai-v{version}"

    files_to_pack: list[tuple[Path, str]] = []
    for fname in INCLUDE_ROOT_FILES:
        src = REPO_ROOT / fname
        if src.exists():
            files_to_pack.append((src, f"{archive_prefix}/{fname}"))

    for dname in INCLUDE_DIRS:
        base = REPO_ROOT / dname
        if not base.exists():
            continue
        for item in sorted(base.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(REPO_ROOT)
            if any(part in EXCLUDED_NAMES for part in rel.parts):
                continue
            if item.name.endswith(EXCLUDED_SUFFIXES):
                continue
            files_to_pack.append((item, f"{archive_prefix}/{rel.as_posix()}"))

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in sorted(files_to_pack, key=lambda pair: pair[1]):
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 17, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            # Preserve executable bit for shell/python entrypoints cleanly.
            mode = 0o755 if src.suffix in {".sh"} or src.name in {"install.py", "qualityboard_cli.py", "validate_skill.py", "pretool_guard.py"} else 0o644
            info.external_attr = mode << 16
            zf.writestr(info, src.read_bytes())

    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    sha_file = out_path.with_suffix(".zip.sha256")
    sha_file.write_text(f"{digest}  {out_path.name}\n", encoding="utf-8")

    return {
        "zip_path": str(out_path),
        "sha256_path": str(sha_file),
        "sha256": digest,
        "file_count": len(files_to_pack),
        "size_bytes": out_path.stat().st_size,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build release-ready ZIP package for QualityBoard AI.")
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "dist" / "qualityboard-ai-v1.0.0.zip"),
        help="Destination ZIP file path",
    )
    parser.add_argument("--version", default="1.0.0", help="Release version string")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    result = build_release_zip(args.output, version=args.version)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Built {result['zip_path']} ({result['file_count']} files, {result['size_bytes']} bytes)")
        print(f"SHA-256: {result['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
