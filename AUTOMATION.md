# Job enrichment and salary workflows

The Workflows page implements conversational versions of the two integration patterns in these SAP Community posts:

- [Updating SmartRecruiters job fields via API when position mapping is not available](https://community.sap.com/t5/human-capital-management-blog-posts-by-sap/updating-smartrecruiters-job-fields-via-api-when-position-mapping-is-not/bc-p/14515104#M10875)
- [Solving SmartRecruiter's salary calculation gap for offer letters using SAP](https://community.sap.com/t5/technology-blog-posts-by-sap/solving-smartrecruiter-s-salary-calculation-gap-for-offer-letters-using-sap/ba-p/14411451)

The app implements API orchestration locally. It does not require a SAP integration tenant to run the manual workflows and does not deploy a SAP integration flow.

## Complete job fields

Choose Complete job fields in Workflows. Chat asks for the job ID, which fields to set and their actual lookup values. Supported fields are industry, function, experience level, employment type and location. Location accepts a predefined identifier or a city and two-letter country code, with an optional region.

The app reads the job, resolves the four standard lookups, skips unchanged values and prepares a JSON Patch request to `PATCH /jobs/{jobId}` using `application/json-patch+json`. Confirm the change in chat. Where possible, a fresh GET checks the result. This does not change the general API's position-mapping limitations or invent a job-property query filter.

## Calculate salary components

Choose Calculate salary components. Chat asks for candidate and job IDs, four existing application field definitions, your approved percentages, and whether the source and outputs are annual or monthly. Field labels are resolved to real IDs. All four fields must be distinct, active NUMBER or CURRENCY fields.

CTC is read from the application; it is not invented. Calculation is:

```text
Basic = CTC × approved basic percentage / 100
HRA = Basic × approved HRA percentage / 100
Special allowance = CTC − Basic − HRA
```

Basic and HRA round to two decimal places using decimal half-up rounding. Negative residuals, invalid numbers and inconsistent mappings are rejected. No annual/monthly conversion is applied: all amounts must use the period you confirm. A CURRENCY CTC retains its currency code; a numeric CTC needs an explicit currency. Each output uses its declared NUMBER or CURRENCY shape.

Only the three outputs are submitted through `PUT /candidates/{id}/jobs/{jobId}/properties`; the source CTC is excluded from the submitted output list. Read-back checks use field IDs. Changes to the source application before applying a prepared result invalidate the plan. The sample percentages in `automation_rules.demo.json` are demonstration values, not a compensation policy.

## Optional event receiver

`event_service.py` can trigger these two workflows from `job.created`, `application.fields.updated` and `application.status.updated`. The full event inventory contains other published events, but this receiver processes only those three. It does not create a subscription automatically.

It binds to `127.0.0.1:8793`. SmartRecruiters cannot call a loopback address from its service. Public delivery requires your own HTTPS reverse proxy forwarding only `/hooks`, an authenticated webhook subscription, a running receiver and tenant testing. This package does not deploy or expose a public endpoint.

For a local dry run, set `SR_WEBHOOK_TOKEN` to a private value of at least 24 characters in your process environment, then run:

```bash
python3 event_service.py --demo
```

Add `--apply` only if you want the synthetic demo workflow to write to demo data. For live operation, supply a JSON rules file, `SR_EXPECTED_COMPANY_ID`, the token, and one of these authorized credential configurations:

- `SR_API_KEY`
- `SR_ACCESS_TOKEN`
- `SR_CLIENT_ID` and `SR_CLIENT_SECRET`

```bash
python3 event_service.py --rules /absolute/path/approved_rules.json
```

Without `--apply`, live mode performs reads and validates proposed changes without submitting them. `--apply` explicitly enables automatic writes under your approved rules after company verification. Do not put credentials in the JSON file. The receiver has a separate memory-only connection from the browser app.

Use `automation_rules.demo.json` as a structural example. The job section supports `by_job`, a `default` mapping, or `source_property` with `by_value` mappings. Values must be actual tenant lookup IDs. The salary section names the four actual field IDs, the two approved percentages, the period and the currency where needed. Adapt and review rules before enabling them.

The subscription must send the configured token in `X-Workbench-Token`. Optionally set `SR_WEBHOOK_SIGNING_KEY` to validate the documented HMAC signature over the unmodified body and relevant headers, with a five-minute timestamp window. Ensure a reverse proxy preserves those headers and body bytes. Never expose `/health` publicly.

An authenticated activation request receives HTTP 200 and the echoed `X-Hook-Secret`. Normal accepted events receive HTTP 202 immediately and are processed in a bounded worker queue. This follows the current published webhook response contract, rather than assuming that the normal delivery acknowledgment is the same as activation.

The receiver stores hashed company/event identifiers and processing states in `.state/events.sqlite3`; it does not persist payloads or credentials. Repeated event IDs are acknowledged without a second write. Unchanged salary outputs and unchanged job values are skipped to reduce update loops. Queue overflow returns an error rather than claiming acceptance. Failed or uncertain writes are not retried automatically: inspect the tenant and event state before replaying.

An accepted HTTP 202 is queue acceptance, not proof that a configuration update succeeded. There is no durable payload queue or automatic recovery after a receiver crash. The receiver is a local integration starting point and requires operational hardening before production deployment.

Relevant official documentation is included through the contract source manifests, including the [SmartRecruiters developer documentation](https://developers.smartrecruiters.com/). Live callback delivery and real tenant changes remain untested.
