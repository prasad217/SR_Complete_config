> **Current v1.3.0:** Read [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for the new modules, crossSystemDataCode, exact non-test tenant targeting, selector and current evidence. Earlier text below describes the previous release.

# Universal organization code resolution — DEF-009
Applies to Access Groups and the shared Screening Question Set criteria resolver. No tenant-specific company names, codes or IDs are hardcoded. All values are resolved within one uniquely identified active organization field, and saved IDs (not display labels or unverified workbook codes) are used in the proposed payload.

## Supported workbook representations
Suppose the tenant's organization field is named Company Name and its current inventory exposes:
- saved ID srv-a, label Example Holdings, code 0007
- saved ID srv-b, label Example Holdings, code 0008

| Workbook heading | Cell value | Meaning |
| --- | --- | --- |
| Company Code | 0008 | Exact exposed `code` or `externalCode`; fallback heading recognized only when it maps to exactly one active Company/Company Name field |
| Company Name | code:0008 | Explicit code selector in existing label-style column |
| Company Name | 0008 | Exact unqualified label/code/saved ID union; ambiguous collisions are rejected |
| Org Field: Company Name [Code] | 0007;0008 | Two exact codes |
| Org Field: Company Name [ID] | srv-b | Exact persisted ID, not guessed external code |
| Org Field: Company Name [ExternalId] | example-ext-8 | Exact `externalId` if actually returned |
| Company Name + Company Code | Example Holdings;Example Holdings / 0007;0008 | Aligned paired labels/codes; verify each name against the code-resolved identity |
| Org Field: Company Name [Code] | id:srv-b | Explicit technical identity selector, when the workbook contains saved IDs instead of business codes |

Use explicit qualifiers whenever a bare name or code might collide. `[Key]` and `key:` select exactly the returned `key` property; this is not automatically assumed to be a code. `code:` resolves only code-named fields. If the tenant exposes the code by another confirmed property, use its explicit supported selector or provide a sanitized field/value response so the contract can be extended. No label-only fallback or first-match selection for a code column.

All values are exact technical strings (including case and leading zeros). Excel values should be stored as Text, or a known zero-only numeric display format. A 16-digit numeric identifier or scientific notation with precision risk requires correction in the source workbook, not guessed padding. Explicit All applies only to a complete criterion; blank never means All. Unavailable, inactive, deleted or archived values cannot be selected. Duplicate labels alone, duplicated code metadata, contradictory name/code, mixed All and restrictions or mismatched companion counts produce review results. Exact field labels take precedence over suffix heuristics; multiple field candidates fail closed.

Access Group reports include field/criteria key, workbook headings, matched selectors, returned label, code metadata and saved IDs. Code changes are checked again before supported Screening Set writes. Access Group writes stay gated because browser list evidence does not provide independent saved criteria. No client tenant was used to confirm how its actual company codes are represented.
