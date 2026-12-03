# Test the two community workflows

Status: implemented and tested with synthetic records. Live tenant write-back, automatic callback delivery and offer-letter output are not signed off. Existing live access remains read-only.

## Open a separate demo

Run from this app folder: `python3 bootstrap.py --demo-only --port 8796`.

The demo-only server rejects live connections and operates on synthetic data. Keep its Terminal window open. The read-only live workspace is separate on port 8794. No paid AI service is needed.

## Job enrichment

Open Workflows → Complete job fields. Supply these answers in order:

1. `demo-job-001`
2. `Industry`, then `financial_services`
3. `Function`, then `engineering`
4. `Experience level`, then `associate`
5. `Employment type`, then `permanent`
6. `Location`, then `Bengaluru`, then `IN`
7. `Done`, review the simulated change, then confirm.

Expected: all five desired values match a fresh demo read. Only values that differ are patched. Repeating the same values should report no change needed.

This updates values on an existing job. It does not create five job-field definitions or change native Position mapping. A SmartRecruiters page already open in another browser may require refreshing to show API changes.

## Salary calculation

Open Workflows → Calculate salary. Supply:

1. Candidate ID `demo-candidate-001`
2. Job ID `demo-job-001`
3. CTC field `Annual CTC`
4. Basic field `Basic salary`
5. HRA field `HRA`
6. Special field `Special allowance`
7. Basic percentage `40`
8. HRA percentage of Basic `50`
9. Period `Annual`
10. Review the calculation and confirm the simulated update.

Expected for annual CTC INR 1,200,000: Basic 480,000; HRA 240,000; Special Allowance 480,000. The source CTC must remain unchanged. These percentages are examples, not an approved company policy.

A synthetic renegotiation from CTC 1,200,000 to 1,500,000 was also tested: Basic 600,000; HRA 300,000; Special Allowance 600,000.

## What remains for tenant acceptance

- Read the selected test job and its actual lookup IDs.
- Read a selected test candidate's application, source CTC and four field definitions.
- Verify output fields are available in the intended offer context and accessible to the integration user.
- Agree the real compensation rules and period.
- After separate authorization for changes, perform controlled write-back and verify stored values with GET.
- Configure a reachable authenticated webhook receiver, subscribe the intended events and verify delivery, duplicates and recalculation.
- Generate the actual test offer and inspect its field mapping, template and rendered values.

The package includes a local event receiver, not a deployed SAP CPI integration or a hosted webhook endpoint. No subscription or live salary update was created in these tests.
