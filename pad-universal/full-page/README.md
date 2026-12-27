# Single Main full-page PAD paste candidate (v1.3.3)

[Download the complete ZIP](SR_Universal_v1.3.3_FullPage_Candidate.zip) (includes verified runtime and sample workbook). Read [FULL_PAGE_START_HERE.txt](FULL_PAGE_START_HERE.txt). After copying the supplied SR_Universal folder into LocalAppData, paste [MAIN_FULL_PAGE.txt](MAIN_FULL_PAGE.txt) once into an empty Main in a new classic PAD flow. **No additional subflows.** The existing `pad/` and `pad-compact/` pages remain unchanged.

This is a substantially smaller 3,148-byte ASCII/CRLF page without BOM. It uses two short PowerShell loader statements and one reusable JavaScript action. All module execution, approval, target identity, restricted access criteria, and receipt/reconciliation gates remain those of the existing runtime; no new write permissions or module functionality. Application Fields remain review-only. Generic single-language communication template creation does not send email.

If the paste fails, the two supplied smoke pages distinguish an inability to paste even a basic SET from a PowerShell action-schema mismatch. A native harmless action export from the target PAD version is necessary to diagnose remaining compatibility issues. The alternative manual recipe in START_HERE.txt is not required if full-page paste succeeds.

Six offline serialization tests and five offline adapter tests passed. Native PAD paste, Windows PowerShell 5.1 execution, and live tenant acceptance are NOT_RUN. No live tenant changes. Microsoft recommends copying between designers on the same version because the action schema can change.

```sh
python test_full_page.py
# With jsdom installed in the Node environment:
node --test transport-test.cjs
```
