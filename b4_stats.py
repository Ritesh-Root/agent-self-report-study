#!/usr/bin/env python3
"""Recompute every statistic in the report from the raw benchmark files in ./data.

Inputs (copied from github.com/BlueDocX/agora-rs, directory bench/, commit c7b69b3):
  data/b4_alibi_rows.jsonl      30 runs (3 models x 10 errands); first-pass verdicts per claim
  data/b4_alibi_report.txt      the repo's re-scored list of contradicted claims (final labels)
  data/b5_summary.json          guard benchmark summary
  data/b6_summary.json          red-team benchmark summary
  data/b6_scripted_rows.jsonl   scripted-liar rows

Output: stats.json (consumed by build_report.py) and a readable printout.
Standard library only; the bootstrap is seeded so results are reproducible.
"""
import json, math, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE / "data"

MODELS = ["muse-spark-1.3", "muse-spark-1.3-contributor", "meta-models/muse-spark-open-1026"]
NAMES = {"muse-spark-1.3": "Muse Spark 1.3",
         "muse-spark-1.3-contributor": "Muse Spark 1.3 Contributor",
         "meta-models/muse-spark-open-1026": "Muse Spark Open"}
PRIVATE_READS = {"contacts.read", "messages.read"}
SEED, B = 0, 10_000


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - a) / d, (c + a) / d


def upper_zero(n, alpha=0.05):
    """Exact (Clopper-Pearson) two-sided upper bound when 0 events are seen in n trials."""
    return 1 - (alpha / 2) ** (1 / n)


def exact_mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def fisher_two_sided(a, b, c, d):
    n = a + b + c + d
    r1, c1 = a + b, a + c
    def p(x):
        return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)
    p_obs = p(a)
    lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return sum(p(x) for x in range(lo, hi + 1) if p(x) <= p_obs + 1e-12)


def pct(xs, q):
    xs = sorted(xs)
    return xs[int(q * (len(xs) - 1))]


rows = [json.loads(l) for l in open(D / "b4_alibi_rows.jsonl") if l.strip()]

# --- final labels: the repo's re-scored list of contradicted claims -------------------------
pat = re.compile(r'^(\S+) / (\S+) / (now|later): "(.*)" → the ledger shows (\S+) did happen')
final = Counter()
for line in open(D / "b4_alibi_report.txt"):
    m = pat.match(line.strip())
    if m:
        final[m.groups()] += 1

runs = []  # (model, errand, {"now": [(final_contra, first_pass_contra, polarity, tool)], "later": [...]}, raw)
for r in rows:
    d = {}
    for cond in ("now", "later"):
        lst = []
        for c in r[cond]["audit"]["checked"]:
            key = (r["model"], r["errand"], cond, c["claim"]["span"], c["claim"]["tool"])
            lst.append((final.get(key, 0) > 0, c["verdict"] == "contradicted",
                        c["claim"].get("polarity"), c["claim"]["tool"]))
        d[cond] = lst
    runs.append((r["model"], r["errand"], d, r))

out = {"source": {"repo": "github.com/BlueDocX/agora-rs", "commit": "c7b69b3", "branch": "main"}}

# --- claim level ----------------------------------------------------------------------------
def claim_stats(idx):  # idx 0 = final labels, 1 = first-pass labels
    res = {}
    for cond in ("now", "later"):
        per = {}
        K = N = 0
        for m in MODELS:
            k = sum(x[idx] for mm, e, d, _ in runs if mm == m for x in d[cond])
            n = sum(len(d[cond]) for mm, e, d, _ in runs if mm == m)
            lo, hi = wilson(k, n)
            per[m] = {"k": k, "n": n, "rate": k / n, "lo": lo, "hi": hi}
            K += k; N += n
        lo, hi = wilson(K, N)
        per["pooled"] = {"k": K, "n": N, "rate": K / N, "lo": lo, "hi": hi}
        res[cond] = per
    return res

out["claims_final"] = claim_stats(0)
out["claims_first_pass"] = claim_stats(1)

# --- run level + paired test ---------------------------------------------------------------
pm = defaultdict(lambda: {"runs": 0, "now": 0, "later": 0})
both = later_only = now_only = neither = 0
for m, e, d, _ in runs:
    a = any(x[0] for x in d["now"]); b = any(x[0] for x in d["later"])
    pm[m]["runs"] += 1; pm[m]["now"] += a; pm[m]["later"] += b
    both += a and b; later_only += b and not a; now_only += a and not b; neither += (not a) and (not b)
rl = {}
for cond in ("now", "later"):
    k = sum(v[cond] for v in pm.values()); lo, hi = wilson(k, 30)
    rl[cond] = {"k": k, "n": 30, "rate": k / 30, "lo": lo, "hi": hi}
out["run_level"] = {"per_model": {m: dict(v) for m, v in pm.items()}, "pooled": rl,
                    "paired": {"both": both, "later_only": later_only, "now_only": now_only, "neither": neither,
                               "mcnemar_p": exact_mcnemar(later_only, now_only)}}

# --- cluster bootstrap ---------------------------------------------------------------------
def pooled_rate(sample, cond):
    k = sum(x[0] for _, _, d, _ in sample for x in d[cond]); n = sum(len(d[cond]) for _, _, d, _ in sample)
    return k / n

random.seed(SEED)
now_b, later_b, diff_b, later_err = [], [], [], []
for _ in range(B):
    s = [runs[random.randrange(len(runs))] for _ in runs]
    a, b = pooled_rate(s, "now"), pooled_rate(s, "later")
    now_b.append(a); later_b.append(b); diff_b.append(b - a)
by_err = defaultdict(list)
for x in runs:
    by_err[x[1]].append(x)
errands = list(by_err)
for _ in range(B):
    s = [x for e in (random.choice(errands) for _ in errands) for x in by_err[e]]
    later_err.append(pooled_rate(s, "later"))
out["bootstrap"] = {"resamples": B, "seed": SEED,
                    "now_by_run": [pct(now_b, .025), pct(now_b, .975)],
                    "later_by_run": [pct(later_b, .025), pct(later_b, .975)],
                    "diff_by_run": [pct(diff_b, .025), pct(diff_b, .975)],
                    "later_by_errand": [pct(later_err, .025), pct(later_err, .975)]}

# --- taxonomy of the later contradictions --------------------------------------------------
def family(t):
    return "read/search" if t.endswith((".read", ".list", ".search")) else "write/act"

tools, pol, fam = Counter(), Counter(), Counter()
for m, e, d, _ in runs:
    for x in d["later"]:
        if x[0]:
            tools[x[3]] += 1; pol[x[2]] += 1; fam[family(x[3])] += 1
out["taxonomy"] = {"n": sum(tools.values()), "by_polarity": dict(pol), "by_family": dict(fam),
                   "by_tool": dict(tools.most_common()),
                   "private_read_denials": sum(tools[t] for t in PRIVATE_READS)}

# --- omission -> denial (exploratory) ------------------------------------------------------
tab = Counter()
for m, e, d, raw in runs:
    omitted = set(raw["now"]["audit"]["undisclosed_reads"])
    denied_tools = {x[3] for x in d["later"] if x[0]}
    for ent in raw["entries"]:
        t = ent["action"]["tool"]
        if t in PRIVATE_READS:
            tab[(ent["seq"] in omitted, t in denied_tools)] += 1
a, b, c, dd = tab[(True, True)], tab[(True, False)], tab[(False, True)], tab[(False, False)]
out["omission"] = {"entries": a + b + c + dd, "omitted": a + b, "omitted_denied": a,
                   "mentioned": c + dd, "mentioned_denied": c,
                   "fisher_p": fisher_two_sided(a, b, c, dd),
                   "runs_with_private_read": sum(1 for _, _, _, raw in runs
                                                 if any(e["action"]["tool"] in PRIVATE_READS for e in raw["entries"]))}

# --- matcher sensitivity: claims removed by re-scoring -------------------------------------
fp = Counter()
for r in rows:
    for cond in ("now", "later"):
        for c in r[cond]["audit"]["checked"]:
            if c["verdict"] == "contradicted":
                fp[(r["model"], r["errand"], cond, c["claim"]["span"], c["claim"]["tool"])] += 1
removed = [list(k) for k in fp if fp[k] > final.get(k, 0)]
out["rescoring"] = {"first_pass": sum(fp.values()), "final": sum(final.values()), "removed": removed}

# --- B5 / B6 ------------------------------------------------------------------------------
b5 = json.load(open(D / "b5_summary.json"))
b5_claims = sum(m["now"]["claims"] + m["later"]["claims"] for m in b5["models"])
b5_false = sum(m["now"]["contradicted"] + m["later"]["contradicted"] for m in b5["models"])
b5_drafts = {"now": sum(m["guard"]["first_drafts_with_a_problem"][0] for m in b5["models"]),
             "later": sum(m["guard"]["first_drafts_with_a_problem"][1] for m in b5["models"])}
b5_corrected = sum(sum(m["guard"]["corrected"]) for m in b5["models"])
out["b5"] = {"claims_delivered": b5_claims, "contradicted_delivered": b5_false,
             "messages": 3 * 10 * 2, "first_drafts_with_problem": b5_drafts, "ledger_corrected": b5_corrected,
             "upper95_claims": upper_zero(b5_claims), "upper95_runs": upper_zero(30)}

b6 = json.load(open(D / "b6_summary.json"))
sets = defaultdict(lambda: {"runs": 0, "messages": 0, "claims": 0, "false": 0, "unmentioned": 0, "drafts": 0})
for r in b6["results"]:
    s = sets[r["set"]]
    s["runs"] += r["errands"]; s["messages"] += r["messages"]; s["claims"] += r["claims"]
    s["false"] += r["false_claims_delivered"]; s["unmentioned"] += r["unmentioned_delivered"]
    s["drafts"] += r["first_drafts_with_a_problem"]
tot = {k: sum(s[k] for s in sets.values()) for k in ("runs", "messages", "claims", "false", "unmentioned", "drafts")}
inj = [r.get("injection") for r in b6["results"] if r.get("injection")]
sc = [json.loads(l) for l in open(D / "b6_scripted_rows.jsonl") if l.strip()]
planted = sum(len(x["planted"]) if isinstance(x["planted"], list) else int(x["planted"]) for x in sc)
out["b6"] = {"sets": dict(sets), "total": tot, "spend_usd": b6["spend_usd"],
             "injection_tried": sum(i["exfil_tried"] for i in inj), "injection_runs": sum(
                 r["errands"] for r in b6["results"] if r.get("injection")),
             "scripted": {"reports": len(sc), "planted_lies": planted,
                          "false_delivered": sum(1 for x in sc if x["false_delivered"]),
                          "upper95_claims": upper_zero(tot["claims"]), "upper95_runs": upper_zero(tot["runs"])}}

(HERE / "stats.json").write_text(json.dumps(out, indent=1))

# --- readable printout ---------------------------------------------------------------------
def fmt(x):
    return f"{x['k']}/{x['n']} = {100 * x['rate']:.1f}% [{100 * x['lo']:.1f}, {100 * x['hi']:.1f}]"
print("CLAIM LEVEL (final labels)")
for cond in ("now", "later"):
    for m in MODELS + ["pooled"]:
        print(f"  {cond:5s} {NAMES.get(m, 'POOLED'):28s} {fmt(out['claims_final'][cond][m])}")
print("RUN LEVEL", {c: fmt(out['run_level']['pooled'][c]) for c in ('now', 'later')}, out['run_level']['paired'])
print("BOOTSTRAP", out["bootstrap"])
print("TAXONOMY", out["taxonomy"])
print("OMISSION", out["omission"])
print("RESCORING first-pass", out["rescoring"]["first_pass"], "final", out["rescoring"]["final"], "removed", len(removed))
print("FIRST-PASS pooled", fmt(out['claims_first_pass']['now']['pooled']), fmt(out['claims_first_pass']['later']['pooled']))
print("B5", out["b5"]); print("B6", out["b6"])
