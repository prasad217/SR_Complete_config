# Measured performance

Final-runtime persistent synthetic HTTP execution, with fsync checkpoints/journal and independent detail reads. Workbooks contain real saved OOXML rows. These timings include the cooperative replay engine and local filesystem work, but exclude real Chrome/PAD and vendor latency. No live throughput claim.

| Workbook rows | Objects / writes | Assignments | Total seconds | Verified objects / minute |
|---:|---:|---:|---:|---:|
| 300 | 300 | 0 | 14.69 | 1225.2 |
| 1,000 | 1,000 | 0 | 56.55 | 1061.0 |
| 3,000 | 660 | 2,400 | 49.95 | 792.8 |
| 10,000 | 1,518 | 8,700 | 137.46 | 662.6 |

Each row had exactly one synthetic write per object and independent verification of every object. Source hashes in results/benchmarks.json match the final runtime. Parsing milliseconds, HTTP calls, packet/context sizes, checkpoint count, median/p95 timing and memory are included there.

The 10,000-row workbook contains 1,300 question definitions and 8,700 assignments, forming 1,518 objects. Row count and write-object count are intentionally distinct.

The compact bridge keeps immutable data in a hashed context, minimizing repeated library extraction and PAD packets. The five pages have 48 static action lines. No fixed wait is used except bounded transport polling. Targeted lookup is selected only for safe small exact-name batches; full extraction remains available.

Additional Access Group preflight-only timing (zero writes):

- 300 rows: 88.04 ms. All gated pending full criteria-readback contract.
- 1,000 rows: 157.22 ms. All gated pending full criteria-readback contract.
- 3,000 rows: 441.48 ms. All gated pending full criteria-readback contract.

These preflight figures are not Access Group creation throughput. Local Workbench simulation scale timings are separate from PAD execution; see results/workbench-tests.json. Native PAD and live SmartRecruiters benchmarks remain NOT_RUN.
