# Tenant selection

Replace the entire [WorkbookReader](../pages/WorkbookReader.txt) subflow in the current five-page flow. Open the intended SmartRecruiters tab in Chrome before running Main. WorkbookReader reads the visible banner before opening the selector. Check the proposed value before continuing. A missing or ambiguous detection leaves the field available for manual entry.

Access Groups requires an ID in Analyze, Create and Update, including mixed selections. Use the full visible banner ending in (ID) for non-test tenants. A test tenant can use the ID alone. A checkpoint with Access Groups but no ID needs a fresh workbook run.

Other modules accept an exact DEV/test/demo/sandbox banner without an ID where supported. Communication Template saves still require an ID in the banner or a test ID. Browser checks and approval before saving remain in force.
