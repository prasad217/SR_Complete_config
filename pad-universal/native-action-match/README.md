# Five-page PAD flow - simplified operation selection

**Replace only [WorkbookReader.txt](pages/WorkbookReader.txt)** if the other four native-action-match subflows are already pasted. Keep MAIN, LibraryLookupEngine, DispatchRequest and ReportEngine unchanged.

1. Copy and replace the complete WorkbookReader subflow; run Main in the classic desktop flow (Power Fx disabled).
2. Select the implementation workbook (.xlsx/.xlsm) or checkpoint.json to resume. The runtime is automatically verified/prepared; no manual runtime files, folder selection or JSON download.
3. In the browser, click the module cards you want (all initially unselected), choose Analyze/Create/Update, and enter the target in the single tenant field. Click **OK - Continue**. Invalid selections show an inline correction; the OK button is not silently disabled.
4. The single target input accepts a bare exact ID for a test tenant, an exact full visible banner ending in (tenant ID) for any tenant, or an exact DEV/test/demo/sandbox banner without an ID where permitted. Access Group and Communication Template writes require an ID. Non-test tenants require the full visible banner. The unchanged browser guard still checks the actual logged-in tenant before any configuration operation.
5. The OK action explicitly confirms the authorized target/integration as stated on the page; a separate plan approval before supported saves remains unchanged. Cancel exits with no writes.

No Advanced settings or separate confirmation checkboxes on the webpage. Defaults are AUTO discovery, ignore hidden/filtered rows, require explicit diversity Yes/No. The existing native Windows selection form is retained only as a fallback if the local listener/browser cannot open; it still has its original controls.

The user's screenshots confirmed the earlier direct webpage was opened by native PAD. The OK button was disabled because an ID was entered in the full-banner field. The new page has a single input and validates on click. The loopback transport, original pinned runtime hashes, independent verification and write approval are unchanged. Offline tests: seven original startup checks, six simplified transport/structure checks and eight JS event-contract checks, including the reported four-module bare-ID case. Native Windows execution of the new simplified page is NOT_RUN. No live tenant access or writes.

Maintainer sources: [simplified-selector](simplified-selector/) includes the readable HTML, template, receiver, generator and tests. Build with `python build_direct_selector.py`; run `python test_simplified_selector.py` and `node --test test_simplified_selector.cjs`. The generated PowerShell embeds only the HTML as a compact gzip asset; the receiver remains readable. The earlier [direct-selector](direct-selector/) and [bundled-startup](bundled-startup/) builder/test folders are historical, not install instructions.
