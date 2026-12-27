# v1.3.3 — Access Group update and email-template create

## Current scope
Application Fields remain the v1.3.2 validation and review path, with no save. Workbook field mappings are unchanged. Job-Specific Sets and Offer Templates remain gated. Screening and Job-Specific Question and Screening Question Set engines are preserved.

## Supplied evidence (sanitized summary)
- New Access Group capture: POST returned HTTP 200 and complete criteria. Separate list and detail GET confirmed the same ID, name, description, company and complete criteria. The subsequent PUT to that ID returned HTTP 200, with criteria changed from all unrestricted to one restricted dimension. The request preserves the full existing criteria metadata (id, active, companyId, refId, refType, creation date, include and exclude). No independent GET after this PUT was supplied, so the new runtime uses the established independent detail route after both writes and tests that behavior offline.
- New Communication Template capture: generic NORMAL_MESSAGE email POST returned HTTP 201 with an empty body. The independent list returned one exact template name and ID, matching subject, HTML body, default locale, zero language variants, EMAIL-only content, enabled criteria, active criteria linked to that template ID/type/company, full include matching the request and empty exclusions. Both the create and GETs used the caller company ID header.
- Existing email templates in the list establish actual bracketed `[m_...]` token syntax and examples for generic email. There is no submitted multilingual or email update save. The capture's new template was in the en locale, had simple paragraph HTML and all criteria selected. The runtime also supports explicit restricted organization values based on the same captured all/values contract; that variant is synthetic-tested, not live-tested.
- No client-specific identifiers, content, HARs or credentials are distributed.

## Access Groups
Select Create or Update separately. The target requires exact authorized tenant ID. Create refuses duplicates; Update requires an existing exact name and reads its full detail. An already identical full configuration is marked EXISTING_VERIFIED. Unrestricted desired groups, exclusions in an existing group, unexpected criteria structure, missing values and ambiguous company codes remain blocked. For Update, the existing criteria metadata is preserved and only requested organization criteria/name-neutral description configuration is changed. The existing name must exactly match the workbook. Any baseline drift, duplicate identity or criteria readback mismatch blocks or halts. The plan includes prior criteria and the approved payload. Independent GET after every write checks full criteria and tenant, not merely receipt or list identity.

## Communication Templates
Select Create and provide the exact authorized tenant ID. Use one row per template with:
- Name, type NORMAL_MESSAGE (or Generic message), one locale observed in the current tenant inventory, Default Language Yes.
- Email subject, body, and Plain text or HTML. Plain text is escaped into a paragraph with line breaks. HTML accepts basic paragraph/list/emphasis tags without attributes, links, images, scripts or embedded resources. Exact visible content is compared in the independent list response, not a success toast.
- Use an exact technical merge token already observed in a generic email in the current tenant, for example `[m_applicant_first_name]` if observed. Do not use guessed tokens, display labels or alternate placeholder syntax. Required merge requirements and observed token catalog are rechecked before Save. This verifies stored tokens; actual candidate-time merge rendering is not tested.
- Organization criteria require explicit selections. Apply to all org fields = Yes is implemented as all current active field criteria selected using the captured enabled-criteria structure, not an unverified global switch. For restricted selections, use No, exact organization codes and Other org fields = All only if appropriate.
- Select Create for new templates; Update mode cannot update or create them. Multiple locale variants and other template types remain gated pending their respective save evidence. No message is sent to any candidate.

Example input (fictional; use different names and real tenant values for testing):
| Communication Template Name | Template Type | Locale | Default Language | Email Subject | Email Body | Body Format | Apply to all org fields |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fixture welcome email | NORMAL_MESSAGE | en | Yes | Status update | Thank you for your interest. | Plain text | Yes |

## Recovery and acceptance
An uncertain save never repeats the POST or PUT automatically. Reconciliation only reads existing identities and full persisted criteria/content; if a unique match exists it is RECONCILED_VERIFIED, otherwise WRITE_UNCONFIRMED. Existing identical configuration is not duplicated. Batch approval explicitly warns of actual Access Group permission criteria changes and email template creation. 
Native Windows PowerShell 5.1, native PAD paste and SmartRecruiters live execution of this candidate remain NOT_RUN. Run approved disposable test records first. The source workbook and Application Fields remain unchanged. The selector starts empty and only selected modules are planned.
