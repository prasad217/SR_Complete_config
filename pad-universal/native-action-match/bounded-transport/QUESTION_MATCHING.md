# Resolve workbook references

Replace WorkbookReader, LibraryLookupEngine, DispatchRequest and ReportEngine together from ../pages in a classic PAD flow. Keep MAIN unchanged. Finish previous work before upgrading and select the workbook for a fresh run. The new pinned runtime uses v1.3.3-q9 alongside prior files.

1. Select Screening Question Sets and Analyze. Chrome must already be signed into the intended tenant. The selector and tenant checks are unchanged.
2. When references are unresolved, a local browser page opens. Check the target, set, source row, wording and ID. Search by name or text. Suggestions include punctuation/case variants and matching references from the existing set. Suggestions require confirmation. Conflicting explicit IDs remain blocked.
3. Choose an existing question or skip the entire item. Copy choices only if identical wording should use the same ID in all remaining sets. Skip unanswered questions only omits unresolved question rows. Organization selections still require a decision. Skip this question only omits one row including any associated knockout settings. Skip entire set excludes the set. Existing assignments remain on update. Check skipped rows before approval. Empty sets and broken branch references are blocked. Review plan returns choices to PAD. Cancel or a 15-minute timeout stops before approval.
4. In Create mode, missing references with eligible matching definitions from Screening Questions can be added individually. Selecting Create from row explicitly includes that definition in the plan even if only sets were selected. Selecting the Screening Questions module separately includes all its eligible rows. Analyze never saves. Review the dashboard and plan before approving any writes.
5. Saved mappings are local suggestions keyed by target, workbook fingerprint, outstanding rows and catalog. Changes may require reselecting. Only existing-record choices are remembered. Skips and creates need fresh choices. See Original and normalized values in the dashboard for mapping decisions.

Organization criteria support exact code and ID selectors, semicolons, newlines and comma lists with complete catalog checks. Quote comma-containing labels when ambiguous. Duplicate single labels offer a choice of IDs where no companion code is supplied. Incomplete catalogs, ambiguous mixed lists and unsupported modules retain review gates.

A fully struck question-name cell excludes its assignment. This supports direct font styles and fully struck rich text. Conditional formatting and mixed formatting are not interpreted as complete exclusions. Excluding a row does not delete an existing assignment.

## Faster question lookup

Keep Screening Questions and Screening Question Sets in the same workbook. The master sheet is read for lookup even when only Screening Question Sets is selected. Its Screening Question Name and Screening Question columns supply the technical name and display text. Column positions can vary. Keep the Field Type heading. A unique master name with matching live wording can distinguish identical labels. Invalid definitions remain ineligible for creation. Explicit question IDs are never overwritten. When the evidence is insufficient, use the search box or open the dropdown to load other library entries. No set choices are authorized by this lookup alone.

When the same technical name occurs several times, one exact matching question text can identify a single live ID automatically. When multiple IDs still match, select the intended library entry once and use the repeat button for identical references where appropriate. The chosen ID follows the assignment through planning and fresh verification. Distinct canonical identities with one technical name can coexist. Branch links still require unambiguous names. Identical assignments are deduplicated and conflicting assignments are blocked.

## Question set organization checks

New Screening Question Sets automatically use All for missing columns and empty or whitespace-only cells. Approval lists the affected fields. For updates, existing criteria are retained when omitted or blank. Unmatched plain names in complete catalogs can be replaced individually with live values in that field. Other entries in a list are retained. Explicit technical selectors, incomplete catalogs and ambiguous list syntax still require correction. Organization choices require fresh confirmation. A run with no eligible operations reports NO WRITES.

## Inactive screening sets

For a new set, leave Active blank, omit the column or choose No to create it inactive. A potential organization overlap now appears as an informational notice for inactive creation. Check the plan before approving. The flow verifies the saved configuration by ID and leaves it inactive. An identical rerun requires no further save. Same-name conflicts and exact duplicate criteria for the same advertisement type remain blocked. Active = Yes and updates retain strict overlap checks. If a response is uncertain, reconcile the saved ID before retrying.

## Idle run recovery

Stop older flows before upgrading. Start a fresh run with the workbook. At write approval, the flow checks the previous owner under an exclusive file guard. After more than 120 seconds without a heartbeat, checkpoint change or journal change, it can archive the owner file when the checkpoint and journal have no unresolved writes. The old run receives a retired.flag marker. Use the new pages for all subsequent runs. Do not restart a retired flow with an old version. If the flow reports a pending write, inspect the specified run and reconcile it before starting over. Do not delete the lock or checkpoint. The local guard covers only flows sharing the same Windows profile.
