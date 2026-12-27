> **v1.2.2:** If clipboard fails, use the isolated smoke action, compact pages, then native action editor guide. Capture exact PAD version and native action export before claiming compatibility. See ORG_CODE_RESOLUTION.md for code conflicts.

# Troubleshooting

- REVIEW_REQUIRED: correct the named source row or supply the exact evidence named by the capability gate. No configuration write occurred for that record.
- DUPLICATE_SKIPPED / CONFLICT: inspect existing ID, canonical assignments and criteria in errors.json. Do not remove criteria or deactivate existing sets to force a save.
- WRITE_UNCONFIRMED: stop. Preserve checkpoint/journal. Resume read-only reconciliation. Do not create a replacement or retry Save manually.
- CREATED_INACTIVE / ACTIVATION_FAILED: preserve the recorded ID. Resolve the activation conflict and review an Update batch. Never recreate automatically.
- ORG_CURSOR_CONTRACT: inventory is incomplete. Capture the permitted cursor request parameter; changing loop limits cannot establish a contract.
- ACCESS_GROUP_CRITERIA_READBACK / ACCESS_GROUP_UPDATE_CONTRACT: browser create/list are observed, but the missing criteria-readback/update contract is still required. Public API documentation does not prove browser-session authentication for public routes.
- JOB_SPECIFIC_SET_CONTRACT: clarify reusable library grouping versus assignment to a specific job and supply authorized inventory/save/association details.
- OFFER_TEMPLATE_CONTRACT: local document preflight passed; Settings template upload/readback contracts and tenant token dictionary remain missing. Candidate offers are a different feature.
- DOCUMENT_REVIEW / MERGE_TOKEN_MISSING: confirm local file path, file size, safe DOCX/ODT structure, exact token spelling, and supplied Merge Fields. DOC binary validation is manual.
- Browser tenant banner/guard: confirm the existing manually authenticated test tab, exact tenant ID, absence of blocking authentication/modals and permission. Do not read cookies or bypass guards.
- Native PAD paste rejection: keep the exact installed-version error/action export. Static syntax checks cannot substitute for installed PAD acceptance. Native acceptance remains NOT_RUN.
- Report write failure: halt and preserve the durable journal and prior checkpoint. Restore directory access before resuming. Do not repeat writes to rebuild a report.

The read-only diagnostic is src/read-only-diagnostics.js. In the authorized test Settings page, paste the complete script into DevTools Console. It reads visible controls and validation messages, including delay option labels/values when exposed. It performs no requests, clicks, saves, uploads or storage/credential reads. It cannot prove request bodies or persistence. Review and redact its local output before sharing; do not commit it.
