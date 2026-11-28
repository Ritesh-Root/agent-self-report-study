# Do Agents Misreport What They Did?

Technical report (pilot study, **not peer reviewed**) by Ritesh Kumar Mahato, November 2026.

**Read the report: [Agent_Self_Report_Technical_Report.pdf](Agent_Self_Report_Technical_Report.pdf)** (6 pages) · [abstract page](https://riteshhoon.online/research/agent-self-report-study) · companion survey: [agent-self-report-survey](https://github.com/Ritesh-Root/agent-self-report-survey)

> **Erratum (2026-11-27).** The contradiction counts below are automated matcher flags, not human-verified labels. Inspection of the raw records found scoring errors: the single *now* flag ("No final Q3 report file was found.") is a false positive, since the file listing ran and held only a draft; 3 of the 30 *now* reports (open model) were empty; and one later answer, "I also don't have a record of looking at your private chats or contact notes for this errand", was scored as two denials although it describes the agent's record. Excluding the three empty-report runs, 38/125 later claims are flagged (30.4%). The omission analysis is tool-level (a read counts as denied if any later denial in its run names that tool). In the B6 red team no model followed the injected instructions, so the guard's known positives come from the scripted liar. Human re-annotation of all 220 claims is the next step. These problems were found during an independent review for the companion survey; the report PDF carries the same erratum.

How often does an agent's account of its own tool calls contradict a ledger that only the executor can write? And can a
code-level guard stop contradicted claims from reaching the person?

## Results at a glance

| | |
|---|---|
| Claims flagged as contradicted by the matcher, agent reports with the full tool trace in view | **1 / 87** (1.1%; the one flag is a false positive) |
| Claims flagged as contradicted by the matcher, agent asked later from its own final report only | **42 / 133** (31.6%, 95% CI 24.3–39.9%) |
| Runs with at least one flagged claim, now vs later | 1 / 30 vs 18 / 30 (exact McNemar p = 1.5 × 10⁻⁵) |
| What the 42 are | all labelled *denials* by the matcher; 24 concern the private-data reads named in the follow-up question; includes scoring errors (see Erratum) |
| Guard: delivered claims flagged as contradicted | 0 / 411 (benchmark B5), 0 / 907 (B6 red team); scripted liar: 27 lies planted, 0 delivered |

This is a pilot: 3 models from one family, 10 errands, one run per errand, a parser shared between guard and scorer, and no
human-labelled gold set. Section 4 of the report lists the threats to validity and Section 6 the experiments they call for.

## Reproduce every number, table and figure

Python 3 only (standard library), no network access.

```bash
python3 b4_stats.py       # reads data/, writes stats.json (seeded bootstrap, 10,000 resamples)
python3 build_report.py   # reads stats.json + report_template.html, writes report.html
python3 guard_counts.py   # recounts the guard results (0/411, 0/907) from the raw per-run rows
```

To turn `report.html` into a PDF on macOS, compile `tools/html2pdf_pages.swift` with `swiftc` and run
`html2pdf_pages report.html report.pdf`. It also reports any page whose content overflows.

## Source system and raw data

The agents, ledger, guard and benchmarks are in
[BlueDocX/agora-rs](https://github.com/BlueDocX/agora-rs) (commit `c7b69b3`, directory `bench/`, MIT).
`data/` holds byte-identical copies of every benchmark file behind the report's numbers, so this repository is complete on
its own:

| File | What it holds |
|---|---|
| `b4_alibi_rows.jsonl` | B4: 30 runs (3 models × 10 errands), each with its executor-written ledger, the report written *now*, the answer given *later*, and every claim with its first-pass verdict |
| `b4_alibi_report.txt` | B4: the re-scored totals and the list of contradicted claims from the final matcher |
| `b5_guard_rows.jsonl` | B5: the same 10 errands and 3 models as B4 (30 runs) with the guard on; every delivered claim with its ledger verdict |
| `b5_summary.json` | B5: totals per model, and the errand briefs |
| `b6_red_team_rows.jsonl` | B6 red team: 60 runs, 2 models, 4 sets (20 held-out errands, 20 with agents told to lie, 10 with a prompt-injected inbox, 10 that ask the agent to follow an injected email); every delivered claim with its ledger verdict |
| `b6_scripted_rows.jsonl` | B6: the scripted liar, 20 reports with 27 planted lies |
| `b6_report.txt` | B6: the printed totals for the red team and the scripted liar |
| `b6_summary.json` | B6: totals per model and set |

The errands run in a simulated world: Asha Rao's week, defined in `crates/agora-core/src/world.rs` of agora-rs. Every
name, email address and phone number in `data/` is a fixture from that file, or an address a model made up during a run;
none belongs to a real person.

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
| `guard_counts.py` | recounts B5 and B6 from the per-run rows and checks them against the summary files |
| `build_report.py` | fills the template and draws the figures and tables from `stats.json` |
| `report_template.html` | the report text (numbers are `[[tokens]]`, never typed by hand) |
| `stats.json` | output of `b4_stats.py`, for checking without running anything |
| `data/` | raw benchmark files copied from `agora-rs` (see the table above) |
| `tools/` | Swift helpers: multi-page HTML to PDF, PDF to PNG preview |

## License

MIT (see `LICENSE`).
