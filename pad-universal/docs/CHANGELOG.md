# Changelog

## 1.2.0 — Final development sprint, 16 December 2026

- Extended the existing five-page flow with Access Group, Job-Specific Set and Offer Template workbook queues and detailed capability-gate outcomes.
- Recovered Access Group browser request logic, replaced tenant-specific/hardcoded criterion labels with active metadata/criteria keys and exact value identities. Existing IDs are preserved. Creation/update stays gated pending complete independent readback evidence.
- Kept Job-Specific Sets separate from Screening Sets; no guessed endpoints or associations.
- Added local DOCX/ODT validation, relative document resolution, hashes and declared-token occurrence checks. Added documented 2 MB/400-character bounds, unsafe archive/XML/OLE rejection and explicit DOC binary-review gate.
- Added three fictional XLSX templates and two fictional document fixtures; retained the original ten templates.
- Added one read-only Shadow DOM diagnostic script for remaining tenant option/selector evidence.
- Extended persistent reports/dashboard to six logical modules; added eligible/failed/unconfirmed counts.
- Reject incomplete Link pagination rather than treating partial inventory as complete; no guessed cursor continuation.
- Preserved DEF-001–007 strict readback, dependency refresh, skip-and-continue, journaling and recovery safeguards. No additional subflows, destructive operations or credential handling.
- Added method-specific API catalog/implementation coverage and precise blocked-capability requirements.

v1.1.2 and earlier ZIPs remain preserved. Their before/after regression proof is historical; the full suite was rerun on the sprint runtime.
