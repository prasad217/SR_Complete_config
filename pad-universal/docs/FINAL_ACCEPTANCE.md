> **Current v1.3.0:** Read [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for the new modules, crossSystemDataCode, exact non-test tenant targeting, selector and current evidence. Earlier text below describes the previous release.

# v1.2.1 correction delivery

The five complete PAD pages and embedded engines were corrected for module selection, empty Job-Specific libraries, workbook progress/cancellation, exact target-label fallback and approval binding. Native clipboard serialization defects were corrected and a whole-page copy helper included. See USABILITY_V121.md for each fix and its evidence boundary.

All runtime regressions, embedded syntax/equivalence checks, clipboard literal checks, PowerShell reader/settings/report tests and persistent synthetic lifecycle/scale tests are recorded in results/validation-summary.json. The source hashes and ZIP manifest identify the exact build. Existing DEF-001–007 and recovery/duplicate safeguards are retained.

This is an offline-tested correction, not a claim that every installed PAD version or SmartRecruiters tenant has been accepted. Native PAD, native Windows Forms/clipboard, Windows PowerShell 5.1 and live SmartRecruiters remain NOT_RUN. No live authorization was provided and no tenant was connected to or changed during this round.

Screening Questions, Job-Specific Questions and Screening Sets retain implemented real write paths. Access Groups, Job-Specific Sets and Offer Templates retain their explicit contract gates. The new optional tenant identification does not remove those gates. Original client workbook acceptance also remains unverified.

Install using Copy-PAD-Page.ps1 and docs/INSTALLATION.md. Prior-version checkpoints must be resumed only with their matching preserved runtime.
