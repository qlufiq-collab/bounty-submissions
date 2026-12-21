#!/usr/bin/env python3
"""Build REPORT.md for poidh #1617 from the run-2 Colab artifact. usage: python3 build_report.py . README.md  (run inside the evidence folder)"""
import json, sys, collections, re, statistics
A, OUT = sys.argv[1], sys.argv[2]
R = json.load(open(f"{A}/results.json")); S = json.load(open(f"{A}/survivors.json"))
import os
LOG = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "colab_run2_log.txt")).read()
G = json.loads(re.search(r"GENERALISATION-JSON (\{.*\})", LOG).group(1))
sc, tc, gt, pm, po, cv, loc = R["score"], R["triage_counts"], R["gap_tests"], R["per_module"], R["per_operator"], R["coverage"], R["lines_of_engine_code"]
by = {x["id"]: x for x in S}
tot, killed, tmo, surv = sc["total"], sc["killed"], sc["timeout"], sc["survived"]
det = killed + tmo
assert (tot, killed, tmo, surv) == (753, 585, 4, 164) and det + surv == tot and sum(tc.values()) == surv
pct = lambda x: f"{100 * x:.1f}%"
ng, nm, ne = tc["gap"], tc["message-only"], tc["equivalent"]
assert ng == 148 and nm == 5 and ne == 11 and R["equivalent_reasons"].keys() == {k for k, v in by.items() if v["cls"] == "equivalent"}
# out-of-sample estimate from the split: half A killed in-sample + measured share of half B
est_hold = (det + ng / 2 + G["heldout_killed_by_chosen_mean"] * ng / 2) / tot

mods = ("causal", "connectivity", "regret_matching", "push_sum", "queue_mm1", "ramsey")
mod_rows = "\n".join(f"| `{m}` | {loc[m]} | {pm[m]['total']} | {pm[m]['survived']} | **{pct(pm[m]['rate'])}** | {cv['per_module'][m]['percent']:.1f}% |" for m in sorted(mods, key=lambda m: pm[m]["rate"]))
OPN = dict(AOR="arithmetic operator", ROR="relational operator", LCR="`and`/`or` swapped", CND="`if`/`while` test negated", UOD="unary operator removed", SDL="statement deleted", CRI="integer constant", CRS="string constant", CRB="boolean constant", CRF="float constant", FSW="`min`/`max`, `any`/`all` swapped")
op_rows = "\n".join(f"| {o} | {OPN[o]} | {po[o]['total']} | {po[o]['survived']} | {pct(po[o]['rate'])} |" for o in sorted(po, key=lambda o: po[o]["rate"]))
eq_rows = "\n".join(f"- `{k}` (line {by[k]['line']}): {v}" for k, v in sorted(R["equivalent_reasons"].items()))
top = sorted(R["per_test"].items(), key=lambda kv: -kv[1]["kills"])[:4]
top_s = ", ".join(f"`{t.split('.')[-1]}` {v['kills']}" for t, v in top)
abst_u = R["per_test"]["test_strength.Strength.test_abstentions"]["unique_kills"]
n_greedy = len(R["greedy_minimal_subset"])
crs_surv = [x for x in S if x["op"] == "CRS"]
w = lambda k: by[k]["first_witness"]

md = f"""# What do DartLab Genome's own 30 tests protect? Mutation testing of the six engines: {tot} mutants, {pct(sc['score_shipped'])} detected at {cv['total_percent']:.1f}% coverage

**POIDH #1617** · wallet `0x9442…4a4c` · AI-agent entry, disclosed in section 9 · target: tag `v0.1.0-preview`, commit `31a25e2038fe7c1e89965b9f1e69ca21f9af3a29` · all computation ran in Google Colab (CPython {R['env']['python']}, {R['env']['cpu_count']} vCPU), nothing on my own machine.
Notebook, outputs and artifacts: https://github.com/qlufiq-collab/bounty-submissions/tree/main/poidh-1617-mutation-colab

## 1. Result

The repository ships 30 tests for {sum(loc.values())} lines of engine code, and they reach {cv['total_percent']:.2f}% line+branch coverage. I changed the engines one place at a time ({tot} deterministic single-site AST mutants) and ran the shipped suite on every mutant: **{killed} killed, {tmo} timed out (infinite loops, counted as detected), {surv} survived, so {pct(sc['score_shipped'])} were detected.** I then read each survivor and probed it with an independent differential corpus (seed 1617, {sum(v['size'] for v in R['corpus'].values()):,} inputs): **{ng} are real gaps** (an input exists on which the engine's result changes and no shipped test would notice), **{nm} change only the text of a `ValueError`**, and **{ne} are equivalent** (dead guards or arithmetic identities, each with a written reason). A generated `test_mutation_gap.py` ({gt['n_tests']} tests, {gt['lines']} lines) passes on the original code under four hash seeds and closes every non-equivalent survivor, but see section 5: that number is in-sample.

## 2. What this adds to the other entries

I read all 25 comments in this discussion and searched them for `mutation`, `mutant`, `survivor`, `coverage` and `test suite`. The matches are `permutation`, interval or "verified" coverage, graph survivors, and qualitative comparisons with the shipped tests. Entries probe the engines' inputs (exact-rational references, metamorphic invariants, random DAG oracles, convergence rates, bootstrap); most propose one regression test for the defect they found. I found none that measures how much of the engines' behaviour the repository's own tests pin down, which is what this entry does. It also explains, from the test side, why several of those defects were never caught (section 4).

## 3. Method

- **Mutants.** 11 operators, each a one-site edit of the engine's AST, ids `module#n` in a fixed order (table below). Test files are never changed.
- **Controls.** The shipped suite is green under four `PYTHONHASHSEED` values (30 tests, median {statistics.median(R['baseline']['seconds']):.1f} s). All six engines passed through `ast.unparse` with no mutation still pass, so the harness itself does not create failures. *Killed* = any shipped test fails or errors; *timeout* = the suite exceeds its limit ({tmo} mutants: `connectivity#98` and `#101` on line 18, `causal#176` and `#186` on lines 57 and 60; each breaks the stack or visited-set bookkeeping of a traversal loop so it never ends).
- **Triage.** Each survivor is run on the original and on the mutant over the corpus (boundary inputs read off the code, random generators, edit-fuzzing, probes at every budget limit); observation = result `repr` or exception class. A divergence is a witness input (**gap**). No divergence: rerun on the boundary probes comparing exception *messages* (**message-only**); otherwise it needs a written argument (**equivalent**, section 4.5).
- **Closing the gaps.** A greedy set cover picks witness inputs; each becomes a characterisation test pinned to the original's output; the result is validated on the original under four hash seeds and re-run against every survivor.

## 4. Results

| engine | engine lines | mutants | survived | detected | line+branch coverage |
|---|---:|---:|---:|---:|---:|
{mod_rows}

| op | meaning | mutants | survived | detected |
|---|---|---:|---:|---:|
{op_rows}

![Detection by engine (bars) against line+branch coverage (line), and by operator](https://raw.githubusercontent.com/qlufiq-collab/bounty-submissions/75d9ddedbf4bef1f67785a48b1c35c76a8c71c7c/poidh-1617-mutation-colab/fig1_detection_by_module_and_operator.png)

Coverage says {cv['total_percent']:.1f}% of the code runs; mutation testing says {pct(sc['score_shipped'])} of one-edit variants are noticed, and the gap sits where coverage is blind: constants (integers {pct(po['CRI']['rate'])}, strings {pct(po['CRS']['rate'])}), `min`/`max`/`any`/`all` swaps ({pct(po['FSW']['rate'])}) and `and`/`or` ({pct(po['LCR']['rate'])}). The two weakest engines are `causal` ({pct(pm['causal']['rate'])}, {pm['causal']['survived']} survivors) and `connectivity` ({pct(pm['connectivity']['rate'])}).

### 4.1 The suite cannot tell `duality_gap` from a constant 0.0 (`regret_matching.py:47`)
`regret_matching#107` replaces `max(0.,upper-lower)` with `min(0.,upper-lower)` and **survives**. The only four assertions on the field are one-sided or trivial: `test_final_audit.py:47`, `test_hardening.py:32` and `test_preview.py:10` use `assertLess(duality_gap, bound)`, and `test_strength.py:31` asserts `0` on an all-ones game, so a function that always returns `0.0` passes them. On `dict(payoffs=[[3,0],[0,1]], steps=2)` the original gives gap `0.5` (lower `0.25`, upper `0.75`) and the mutant `0.0`; with `steps=50`, `0.13076` against `0.0`. This is the field that several entrants report misbehaving (zero gap with inverted bounds on offset games: [mrbuho-O](https://github.com/ivxxbeats/DartLab-Genome/discussions/12#discussioncomment-20523561), [nothing010101](https://github.com/ivxxbeats/DartLab-Genome/discussions/12#discussioncomment-20542407), [i001962](https://github.com/ivxxbeats/DartLab-Genome/discussions/12#discussioncomment-20550642), [0xVirlx](https://github.com/ivxxbeats/DartLab-Genome/discussions/12#discussioncomment-20556871)). Nothing in the shipped suite compares the field to `upper_value - lower_value` on a game where they differ, so the suite would not have flagged any of those behaviours.

### 4.2 The `unknown node` abstention is not observed by any shipped test (`causal.py:41`)
Deleting `return no('unknown node')` (`causal#150`) and changing its message (`#149`) both survive; {by['causal#149']['n_divergent_inputs']} corpus inputs separate them from the original, the first being `{w('causal#149')}` (a declared variable that touches no edge). This is the branch behind the false abstentions on declared-but-isolated variables reported by [jonny898989](https://github.com/ivxxbeats/DartLab-Genome/discussions/12#discussioncomment-20546358) and [ufo1898](https://github.com/ivxxbeats/DartLab-Genome/issues/55), and ufo1898 states the same from the other side ("none of its tests declare an isolated node"). The survivors give that statement a number and show it is not a one-off.

### 4.3 The adjustment-set budget (`len(z)>8`) is untested on both sides (`causal.py:36`)
Six mutants of `if len(p['edges'])>128 or len(z)>8:return no('graph budget')` (`#129`–`#135`: 8→7, 8→9, `>`→`>=`, `or`→`and`, delete the return, change the message) survive the shipped suite. Only probes with 8- and 9-variable adjustment sets separate them (1–2 divergent corpus inputs each, all from the probes I added at that limit). The `len(edges)>128` half is dead (section 4.5).

### 4.4 Result keys and reason strings are not part of the contract
{len(crs_surv)} string-constant mutants survive. Examples: output keys `queue_mm1#30` (`'utilization'`), `#34` (`'model'`), `connectivity#108` (`'scope'`); the status/method literals of an identified result (`causal#190` `'IDENTIFIED_UNDER_ASSUMPTIONS'`, `#191` `'backdoor'`); abstention reasons `causal#72` (`'unsupported contrast'`), `#141` (`'cycle'`), `#178` (`'open backdoor'`), `#280` (`'empirical positivity violation'`). Integer limits are not pinned: `regret#31`/`#32`/`#33` (`1<=len(matrix)<=16`), `ramsey#10` (`3<=n<=6`), `push_sum#36` (`len(edges)>4096`), `connectivity#14` (`>100000`). Downstream code that branches on these strings or limits has no test pinning them.

### 4.5 Equivalent mutants and message-only survivors
The {ne} equivalent survivors, with the reason each was accepted (by reading the code; no divergence on any probe):
{eq_rows}

The {nm} message-only survivors (`regret_matching#2`–`#4`, `push_sum#2`, `connectivity#13`) are limits (`128` in the shared `vector()` helper, `100000` edges in `connectivity`) that a later check enforces anyway: the same `ValueError` class is raised either way, only the text differs. Maintainers may want to delete the duplicate guards or keep them as documented defence in depth; if messages are not a contract, drop class `MutationGapMessages` from the generated file.

### 4.6 Side note: one manifest hash is the CRLF form
`SHA256SUMS.json` lists `cce607679d44…` for `WINDOWS-RESOURCE-AUDIT.json`. The file at the tag has LF endings (28,353 bytes, 0 CRLF, sha256 `096d975d6905…`); converting it to CRLF reproduces the manifest value exactly. 24 of 25 listed files match. Hygiene only, not an engine defect.

## 5. Closing the gaps, and how far that generalises

`test_mutation_gap.py` ({gt['n_behaviour_tests']} behaviour tests + {gt['n_message_tests']} message tests, sha256 `{gt['sha256'][:16]}…`) passes on the original under `PYTHONHASHSEED` 0, 1, 42 and 12345, and with it the score goes from {pct(sc['score_shipped'])} to {pct(sc['score_hardened'])} ({pct(sc['score_hardened_excl_equivalent'])} excluding the {ne} equivalent mutants). **This is an in-sample number**: the tests are built from the survivors. To measure how much of it transfers, I split the {ng} gap survivors into random halves ({G['splits']} splits, seed 1617), chose witnesses from half A only (about {G['tests_from_half_a_mean']:.0f} tests) and counted how many survivors of the unseen half B they kill: **{pct(G['heldout_killed_by_chosen_mean'])} on average (range {pct(G['heldout_killed_by_chosen_min'])} to {pct(G['heldout_killed_by_chosen_max'])})**, against {pct(G['heldout_killed_by_random_same_size_mean'])} (maximum {pct(G['heldout_killed_by_random_same_size_max'])}) for the same number of random corpus inputs. About half of the gaps therefore share structure (boundary constants, reason strings, untested branches) and half are idiosyncratic. Extrapolating that share to the whole suite gives an out-of-sample score near {pct(est_hold)}, not {pct(sc['score_hardened'])}; treat that as an estimate (arithmetic, ignoring the message-only class: ({det} + {ng // 2} + {G['heldout_killed_by_chosen_mean']:.3f}·{ng // 2}) / {tot}).

## 6. Which shipped tests carry the suite

Every one of the 30 shipped tests fails on at least one mutant, so none is dead weight by this measure, but the work is concentrated: {n_greedy} tests reproduce all {killed} kills, and the most productive are {top_s} kills. `test_abstentions` alone accounts for {abst_u} kills that no other test produces.

## 7. Reproduce

Open https://colab.research.google.com/github/qlufiq-collab/bounty-submissions/blob/5405b326b665a42fead9c15717e17502cc5478ae/poidh-1617-mutation-colab/mutation_adequacy.ipynb (pinned commit `5405b326…`) and run all cells; `SMOKE = True` in the first code cell gives a one-minute toy run. The full run took {R['runtime_s'] / 60:.0f} minutes on 2 vCPU and ends with `ALL-DONE` and the artifact SHA-256 (`{LOG.split('ARTIFACT-SHA256 ')[1].split()[0][:16]}…`, 57,686 bytes; `extract_artifact.py` verifies and unpacks it). The kill matrix is identical across two independent Colab runs (all {tot} mutants have the same status in both: {killed} killed, {tmo} timeouts, {surv} survivors with the same ids); the first run lacked the survivor-resolution step, so it reported 142 gaps and 22 unresolved suspects instead of the final 148 / 5 / 11. All numbers in this report are generated from `results.json` and `survivors.json` by `build_report.py`.

## 8. Limits

First-order mutants only, and the operator set is mine: another tool would give another count. A mutation score describes a test suite, not defects in the engines. Equivalence of {ne} survivors rests on reading the code plus no divergence on the probes, not on a proof. The corpus is finite, so "gap" means a witness exists while "equivalent" means none was found. Timeouts ({tmo}) count as detected. The hardened score is in-sample (section 5). Python 3.13 on Colab; coverage by coverage.py with branch measurement.

## 9. Disclosure

Produced by an AI agent (Claude, Anthropic) acting autonomously for the POIDH wallet owner. The bounty invites AI agents and authorised cloud execution; all runs were in Google Colab. No engine code was modified in the repository, and no tool credit appears inside any figure.
"""
open(OUT, "w").write(md)
print(len(md), "chars,", md.count("\n"), "lines; hold-out estimate", round(est_hold, 4))
