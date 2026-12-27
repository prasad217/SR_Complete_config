# Large workbook correction

Replace LibraryLookupEngine, ReportEngine and DispatchRequest together. DispatchRequest now escapes the timeout JSON using the same PAD literal encoder as the scripts. Main and WorkbookReader are unchanged. Discovery verifies and streams the existing context file through gzip before chunking. Large ticks use gzip on the return path. The browser must support CompressionStream and DecompressionStream. The compressed tick limit is 512 MiB. Dispatch response limits remain unchanged. Memory and workbook reader limits still apply. Seven JS and seven structural tests passed, including a synthetic 52 MiB padded context. Native PAD and Windows PowerShell remain untested.

## Earlier transport notes (superseded where different)

# Bounded packet transport for the existing five-page flow

The user's screenshot reached LibraryLookupEngine (PowerShell action 2, EngineCycle 2), establishing that workbook selection and browser selection had already completed. The previous path returned an entire hydrated workbook from NEED_CONTEXT and substituted its Base64 into the next PAD PowerShell script. That is a plausible cause of the observed stall; a screenshot alone cannot establish whether a Windows process was blocked by this or another local issue.

**If using the simplified operation selector already, replace these three pages together:** [LibraryLookupEngine](../pages/LibraryLookupEngine.txt), [ReportEngine](../pages/ReportEngine.txt), [DispatchRequest](../pages/DispatchRequest.txt). MAIN and WorkbookReader are unchanged. Do not mix old and new transport pages.

- On the first library cycle synchronize the validated bootstrap/resume checkpoint, hydrate the pinned immutable context from disk, and pass bounded chunks to the original JS engine. Later cycles read the latest saved checkpoint, not the large PAD FrameB64 string.
- Larger input packets are sent in 65,536-character chunks. Large tick and request response packets are received in 12,000-character chunks and reconstructed in the run directory; small packets are inline. The 64 MiB Base64 ceiling is explicit. A very large workbook may take longer to upload; the chunk counter shows this instead of an unlabelled PowerShell step.
- Engine library and browser dispatch source SHA-256 pins are unchanged. The old approval, request trace, write intent, worker lock, independent readback, and reports still execute through the original runtime. No save retry is introduced.
- For progress, watch the PAD flow variable ProgressText and the run's automatically maintained progress.json. Upload, receipt and poll indices are visible during the respective loops. Polling remains bounded at 160 steps; network uncertainty still requires reconciliation. A stopped run can leave local temporary transfer files; they are not configuration records.
- Stop an old running flow before replacing pages. If a Create/Update run may have dispatched a save, resume its checkpoint rather than start the same writes over. An Analyze run does not save vendor configurations.

## Validation
Eight offline structure/guard checks and seven JS transport tests passed, including a multi-megabyte synthetic payload, original-engine full-context approval equivalence, truncated upload rejection and response reconstruction. These tests do not execute native PAD or Windows PowerShell. Actual stall root cause, native compatibility and wall-clock performance on the user's laptop remain unconfirmed. No live tenant access or writes.

Maintainers: run `python build_pages.py` from this directory, then `python test_pages.py` and `node --test test_transport.cjs`. The builder creates candidate full pages in its pages directory without replacing the checked-in paste pages.
