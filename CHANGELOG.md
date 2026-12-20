# Changelog

## V1.0.0

[Release notes](docs/release-notes-v1.0.0.md) · [GitHub release](https://github.com/a36zz/qualityboard-ai/releases/tag/v1.0.0)

### Added

- A canonical Agent Skills package, four executive roles, and a local Python and SQLite governance engine.
- Versioned plans, PDCA cycles, KPI history, evidence records, risk registers, and English-language reports.
- Multilingual intake, platform installers, optional host hook configurations, scheduler guidance, and three synthetic demonstrations.
- [PolyForm Noncommercial License 1.0.0](LICENSE) for the V1.0.0 codebase, with [separate commercial licensing](COMMERCIAL-LICENSING.md).

### Hardened

- Bound execution and resume to credential verification against a host-pinned Owner policy. Legacy approval records need fresh approval.
- Required approved KPI comparisons and matching SHA-256 evidence for live passing results and finding closure.
- Strengthened input screening, redaction, scope checks, and fail-closed handling of invalid approvals.
- Corrected interval scheduler guidance and hook reinstall behavior, including paths containing spaces.
- Updated the [compatibility evidence](docs/compatibility.md) to distinguish local, installation, discovery, and runtime results.

## 0.0.1

Initial repository scaffolding at `3f7c3c7`.
