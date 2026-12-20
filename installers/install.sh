#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (>= 3.10) is required to run the QualityBoard AI installer." >&2
  exit 1
fi

exec python3 "${SCRIPT_DIR}/install.py" "$@"
