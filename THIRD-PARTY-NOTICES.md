# Third-Party Notices

QualityBoard AI is an independent personal engineering project authored and owned by **Ahmed Alansari** (Copyright © 2026 Ahmed Alansari).

## Core Framework Runtime

The core QualityBoard AI implementation (`skills/qualityboard-ai/scripts/`) uses **only the Python 3 standard library** (`sqlite3`, `json`, `pathlib`, `argparse`, `hashlib`, `uuid`, `re`, `datetime`, `zipfile`, `shutil`, `tempfile`, `contextlib`, `unicodedata`, `dataclasses`, `typing`).

- **Zero third-party Python packages are vendored or required at runtime.**
- **Zero external paid APIs, cloud SDKs, or proprietary agent frameworks are bundled.**

## Standards and Optional External Tooling Referenced

QualityBoard AI targets interoperability with external standards and optional developer tools that are **not** bundled or redistributed in this repository:

| Component / Standard | Relationship | License / Governance Reference |
| :--- | :--- | :--- |
| Agent Skills Specification | Format standard implemented by `SKILL.md` | Published by Agent Skills (`https://agentskills.io/specification`) |
| PolyForm Noncommercial License 1.0.0 | Unmodified software license text in `LICENSE` | PolyForm Project (`https://polyformproject.org/licenses/noncommercial/1.0.0/`) |
| Python 3 Standard Library | User-provided host runtime (`>= 3.10`) | Python Software Foundation License |
| `pytest` (Optional Dev/CI Runner) | Optional external test runner used in CI | MIT License (not bundled in repository) |

If any third-party components are added in future releases, their attribution, license text, and compatibility notes will be recorded in this file before release.
