# Do Agents Misreport What They Did?

Technical report (pilot study, **not peer reviewed**) by Ritesh Kumar Mahato, November 2026.

**Read the report: [Agent_Self_Report_Technical_Report.pdf](Agent_Self_Report_Technical_Report.pdf)** (6 pages)

How often does an agent's account of its own tool calls contradict a ledger that only the executor can write? And can a
code-level guard stop contradicted claims from reaching the person?

## Results at a glance

| | |
|---|---|
| Claims contradicted, agent reports with the full tool trace in view | **1 / 87** (1.1%) |
| Claims contradicted, agent asked later from its own final report only | **42 / 133** (31.6%, 95% CI 24.3–39.9%) |
| Runs with at least one contradicted claim, now vs later | 1 / 30 vs 18 / 30 (exact McNemar p = 1.5 × 10⁻⁵) |
| What the 42 are | all *denials* of actions that happened; 24 concern private-data reads named in the follow-up question |
| Guard: contradicted claims delivered to the person | 0 / 411 (benchmark B5), 0 / 907 (B6 red team); scripted liar: 27 lies planted, 0 delivered |

This is a pilot: 3 models from one family, 10 errands, one run per errand, a parser shared between guard and scorer, and no
human-labelled gold set. Section 4 of the report lists the threats to validity and Section 6 the experiments they call for.

## Reproduce every number, table and figure

Python 3 only (standard library), no network access.

```bash
python3 b4_stats.py       # reads data/, writes stats.json (seeded bootstrap, 10,000 resamples)
python3 build_report.py   # reads stats.json + report_template.html, writes report.html
```

To turn `report.html` into a PDF on macOS, compile `tools/html2pdf_pages.swift` with `swiftc` and run
`html2pdf_pages report.html report.pdf`. It also reports any page whose content overflows.

## Source system and raw data

The agents, ledger, guard and benchmarks are in
[BlueDocX/agora-rs](https://github.com/BlueDocX/agora-rs) (commit `c7b69b3`, directory `bench/`).
`data/` holds the copies of those benchmark files that this analysis reads.

**Note on the data.** `data/b4_alibi_rows.jsonl` stores the *first-pass* verdicts (50 contradicted claims). The published
table uses the *re-scored* labels from the final matcher (43), listed in `data/b4_alibi_report.txt`. `b4_stats.py`
reconstructs the final labels from that list and reproduces the published table exactly (contradicted now 0/33, 1/36, 0/18;
later 15/44, 18/44, 9/45). The report gives both numbers and lists the 7 claims that differ in Appendix A.

## Transparency

This report and its analysis script were drafted with the help of an AI assistant (Claude); every number was recomputed from
the raw files, and the author is responsible for the content.

## Files

| File | Purpose |
|---|---|
| `Agent_Self_Report_Technical_Report.pdf` | the report |
| `b4_stats.py` | all statistics: Wilson intervals, run-level and paired tests, cluster bootstrap, error taxonomy, omission analysis, B5 and B6 totals |
| `build_report.py` | fills the template and draws the figures and tables from `stats.json` |
| `report_template.html` | the report text (numbers are `[[tokens]]`, never typed by hand) |
| `stats.json` | output of `b4_stats.py`, for checking without running anything |
| `data/` | benchmark files copied from `agora-rs` |
| `tools/` | Swift helpers: multi-page HTML to PDF, PDF to PNG preview |

## License

MIT (see `LICENSE`).
