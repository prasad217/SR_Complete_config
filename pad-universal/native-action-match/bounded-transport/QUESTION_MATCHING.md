# Resolve workbook references

Replace WorkbookReader, LibraryLookupEngine, DispatchRequest and ReportEngine together from ../pages in a classic PAD flow. Keep MAIN unchanged. Finish previous work before upgrading and select the workbook for a fresh run. The new pinned runtime uses v1.3.3-q2 alongside prior files.

1. Select Screening Question Sets and Analyze. Chrome must already be signed into the intended tenant. The selector and tenant checks are unchanged.
2. When references are unresolved, a local browser page opens. Check the target, set, source row, wording and ID. Search by name or text. Suggestions include punctuation/case variants and matching references from the existing set. Suggestions require confirmation. Conflicting explicit IDs remain blocked.
3. Choose an existing question or skip the entire item. Copy choices only if identical wording should use the same ID in all remaining sets. Skip remaining excludes each item with an unanswered row. Review plan returns choices to PAD. Cancel or a 15-minute timeout stops before approval.
4. In Create mode, missing references with eligible matching definitions from Screening Questions can be added individually. Selecting Create from row explicitly includes that definition in the plan even if only sets were selected. Selecting the Screening Questions module separately includes all its eligible rows. Analyze never saves. Review the dashboard and plan before approving any writes.
5. Saved mappings are local suggestions keyed by target, workbook fingerprint, outstanding rows and catalog. Changes may require reselecting. Only existing-record choices are remembered. Skips and creates need fresh choices. See Original and normalized values in the dashboard for mapping decisions.

Organization criteria support exact code and ID selectors, semicolons, newlines and comma lists with complete catalog checks. Quote comma-containing labels when ambiguous. Duplicate single labels offer a choice of IDs where no companion code is supplied. Incomplete catalogs, ambiguous mixed lists and unsupported modules retain review gates.

A fully struck question-name cell excludes its assignment. This supports direct font styles and fully struck rich text. Conditional formatting and mixed formatting are not interpreted as complete exclusions. Excluding a row does not delete an existing assignment.
