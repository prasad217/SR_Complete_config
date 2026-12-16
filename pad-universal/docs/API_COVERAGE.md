# API and browser coverage

API_COVERAGE.csv contains all 325 exact method/path operations from the recovered official catalog, including GET/POST/PUT/PATCH/DELETE where present. Classifications describe contract availability, not successful runtime execution. This catalog is not claimed to exhaust the vendor's current API surface. Existing Workbench root files are preserved separately from this PAD delivery.

| Runtime surface | Methods / evidence | Implemented use |
|---|---|---|
| Screening library | Captured internal scoped lookup/detail and normal editor controls | Library/Job-Specific creation and supported updates; all fields read back independently |
| Screening criteria sets | Captured GET list/detail, POST, PUT and PUT activation | Strict assignment-preserving lifecycle and reconciliation |
| Access Groups browser | Captured GET list and POST create | Read/preflight only in final runtime; independent criteria/update evidence missing |
| Dynamic organization metadata/values | Captured GET fields and values, observed response continuation token | Exact ID mapping; continuation only with established request parameter |
| Offer Template Settings UI | Official training describes upload/edit/preview; no supplied request bodies/selectors | Local preflight only; comprehensive read-only diagnostic delivered |
| Job-Specific Set administration | No reusable set save/readback evidence found | Separate parser queue and gate |

Public Access Group API documents list, create, get, update and delete. It requires its own authenticated API integration and configuration_read/configuration_manage access. This delivery keeps the existing browser-session security model and does not extract credentials or pretend browser authentication establishes public API access.

P1 offer/job properties, hiring-process, approval-workflow and role definitions were reviewed against the catalog. Candidate-offer writes, workflow approval decisions and role assignments are not evidence of configuration-definition create/update. Those admin write capabilities remain Not yet investigated unless individually documented in the CSV. No new P1 write executor was enabled.

Sources reviewed 16 December 2026:
- [Official Access Groups management endpoints](https://developers.smartrecruiters.com/changelog/new-access-groups-management-endpoints)
- [Create Access Group request](https://developers.smartrecruiters.com/reference/configurationaccess-groupcreate)
- [Access scopes](https://developers.smartrecruiters.com/docs/access-scopes)
- [SAP Academy Offer Template administration](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/creating-offer-templates_a6706712-b75c-4dd0-8727-550df78356d2)
- [SAP Academy question library/scope model](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/using-standard-application-screening-questions_ad606043-b779-49e6-87e5-41aaecf6b075)

No raw captures, tenant field IDs, user cookies or confidential documents are included.
