# QualityBoard AI V1.0.0 Beta candidate

- **Author and Owner** · Ahmed Alansari
- **Review branch** · `development/v1.0.0`
- **Status** · Pending Owner acceptance and the controlled runtime walkthrough. [Pull request #1](https://github.com/a36zz/qualityboard-ai/pull/1)

## Included in the candidate

- A canonical Agent Skills package and a local Python governance engine with four executive roles, recorded board deliberations, and versioned action plans.
- Credential-verified Owner approval bound to the active plan. The host administrator pins the verifier, and the Owner approves from a trusted terminal.
- KPI evaluation against approved criteria and checksummed workspace evidence. A matching live result can resolve an open finding. Dry runs remain unverified.
- SQLite history and English-language reports. Intake supports English, Modern Standard Arabic, Gulf Arabic, and mixed input.
- Installer verification, optional host hooks, and scheduler guidance for cron, Windows Task Scheduler, and systemd. Exact multi-day intervals require an elapsed-time scheduler.

## Verification and release gate

Implementation baseline `6fec2d7` passed 59 tests locally and CI on Python 3.10–3.12. The controlled CLI run used an isolated test credential and two measured unit test runs. The first opened a finding, the second resolved it, and the audit chain passed. Skill discovery was verified in one supported agent host. A model turn in that host was blocked by authentication, and the Owner-led end-to-end walkthrough remains open. [Compatibility and evidence](compatibility.md) · [Controlled verification](getting-started.md#controlled-beta-verification)

Host isolation and trusted telemetry are required for the security guarantees described in the [security architecture](security.md). Live host hook delivery, background scheduling, and Windows registration remain unverified on this baseline.

## License

QualityBoard AI is source-available under the [PolyForm Noncommercial License 1.0.0](../LICENSE). Commercial use outside the license permissions requires a separate written agreement with Ahmed Alansari. [Commercial licensing](../COMMERCIAL-LICENSING.md)
