# v1.3.1: targeted organization search

## Actual capture evidence

Two new HARs were supplied: Access Group (9 entries) and Screening Question Sets (8 entries). Every entry was GET. The Access Group capture included:
- An unrestricted organization-values response with 100 values and a continuation token.
- A real server-side label-search endpoint `/backoffice/web/criteria/<field-id>/values?query=<search>&applyCriteriaAvailability=false`.
- Filtered results with continuation tokens, an empty completed result, and a four-result completed response with an explicit null continuation token.
- The access-group list with 201 identities and only ID, name, description. No persisted criteria or save contract.
The Screening Question Sets capture included active organization field metadata and a list of 15 sets with criteria, ID, name, active flag and job ad type, but no assignments or save request. Existing versioned Screening Set save/readback paths are preserved; these captures alone do not establish new write paths.

## Workbook guidance

For large organization value lists, add both exact label and code columns e.g.
`Org Field: Company [Label]` and `Org Field: Company [Code]`.
Use the actual tenant label and exact business code (text, including leading zeroes). A pair is matched to an exact unique persisted ID among the complete filtered label results. The matched code property can be `crossSystemDataCode`. Multiple labels/codes must align in order. The sample workbook's Access Groups sheet already illustrates this, and the same convention works in Screening Question Sets and new modules.

The runtime first attempts complete inventory. If a continuation contract is missing, it uses captured label search for exact, explicitly qualified labels or aligned name/code pairs. It caches each exact query per discovery, requires a complete terminal null cursor, filters to exact labels, checks availability and unique code/ID, and reports the resolution scope. It never treats a filtered search as full inventory. A code-only or unqualified value in a partially paginated field remains blocked until complete evidence is available; no code-search contract was captured. If the complete filtered response still has a continuation, the affected row remains blocked, not the entire batch. Full-inventory resolution behavior is unchanged. A paired code is scoped to the exact label in filtered mode, rather than claiming its global uniqueness across unseen labels. All still needs explicit authorization in the workbook.

Before an existing supported Screening Set write, the runtime reissues the exact label search, compares persisted identity/label/code and availability, and re-resolves the approved criteria. Drift prevents dispatch. Existing inactive-save/readback and activation mechanisms remain in place. The new tests simulate actual POST and independent GET for Screening Sets; no live tenant was accessed.

## Actual remaining Save evidence

The new captures did not contain any POST, PUT, PATCH or DELETE. For the requested completion of Access Groups, Application Fields and Communication Templates, in an authorized test tenant remove the Network method filter, record from before the real Save button click, return to the library and reopen the saved record. Capture the relevant successful write request and independent readback. Use a fictional disposable configuration. For a code-only query, search a known exact business code in the UI and record whether it returns the exact code with a terminal cursor. If the UI cannot search by code, capture the real continuation request instead.

Review-only gates are not removed by read-only evidence. This release continues the v1.3.0 work and does not claim completed production or Windows acceptance. See [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for the full module scope and missing evidence. No raw HAR or real client data is included.
