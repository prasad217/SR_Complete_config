# v1.2.1 measured performance

Final source hashes are in results/benchmarks.json. All measurements use local durable synthetic HTTP writes and independent persisted detail reads; native PAD/browser/vendor latency is not measured.

| Saved workbook rows | Objects / actual synthetic writes | Assignments | Total seconds |

|---:|---:|---:|---:|

| 300 | 300 | 0 | 13.77 |

| 1,000 | 1,000 | 0 | 56.96 |

| 3,000 | 660 | 2,400 | 42.54 |

| 10,000 | 1,518 | 8,700 | 128.38 |



The corrected reader separately parsed the 10,000-row workbook in 2.92 seconds and emitted 57 sheet/row progress events. Native WinForms responsiveness remains NOT_RUN.



The 10,000 rows form 1,518 objects and 8,700 assignments. All write objects passed independent synthetic readback. Row count is not write count. Median/p95 timings, request counts, checkpoint writes, memory and packet/context sizes are in the JSON.



The five generated pages contain 51 static action lines. Non-currency batches skip currency discovery. Job-Specific-only FULL discovery skips the Screening inventory. Unselected modules do not request unrelated organization values. Fill/style resolution is cached; unselected Offer Template documents are not opened in bootstrap. All readiness waits remain bounded.



Access Group preflight-only 300/1,000/3,000 timings are in results/sprint-planning-benchmarks.json and contain zero writes. They are not Access Group execution throughput.
