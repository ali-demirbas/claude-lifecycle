---
name: lifecycle-results
argument-hint: "[results-file-or-description]"
description: Close the measurement loop. Ingest journey performance data from the CRM (holdout/lift results, opens, conversions), evaluate it against the incrementality doctrine, and recommend keep/promote/demote/kill per journey — plus maintain the failed-strategies log that stops the engine from re-proposing what didn't work. Use when the user says "sonuçları gir", "results", "performans verisi", "holdout sonuçları", "test sonuçları geldi", "journey performansı".
metadata:
  version: 0.4.3
  category: measurement
  updated: "2027-01-02"
---

# Lifecycle Results — Closing the Loop

The engine generates journeys and KPIs; this skill reads what actually happened and feeds it back. It **recommends** — promotion, demotion, and deletion are always the user's call. Doctrine: `${CLAUDE_PLUGIN_ROOT}/knowledge/measurement.md` — every rule there binds this skill.

## When NOT to use this

- **No performance data exists yet** — the journey hasn't launched, or has launched but no measurement window has closed — there's nothing to ingest; using this skill early just returns "insufficient data" against every journey instead of a real verdict.
- **The ask is whether the CRM setup fires correctly BEFORE launch** — that's `lifecycle-qa` (trigger correctness), not this skill (outcome measurement after real users have gone through it).
- **The ask is a structural or methodological review of a journey's design** — that's `lifecycle-audit`. This skill evaluates measured outcomes against the incrementality doctrine; it doesn't review the design itself.

## Step 1 — Ingest

Accept results in any form the user has: CSV export, pasted table, or plain description. Per journey, collect what exists:
- the journey's `measurement.design` (holdout, none_service, pre_post, none_low_volume, other) — it decides the evaluator in Step 3
- for a holdout: **assigned** (randomized) participants per arm, delivered counts, conversions per arm, window covered; participants and conversions are always recorded separately
- for other designs: the operational outcomes or alternative the journey's `measurement` block names
- per-step diagnostics (opens, clicks, unsubscribes) if available
- which copy variant ran (A/B) and its `strategy`/`hypothesis` labels from the copy output

Missing fields are recorded as missing — never interpolated.

**Pull instead of paste, when the data allows it.** If a GA4 connection is live (the same MCP `lifecycle-connect` uses) **and** holdout membership is recorded in GA4 — a user property or event param such as `lifecycle_group` = `control|exposed`, plus the journey id — pull entered/control counts and conversions per group with `run_custom_report` over the journey's measurement window, instead of asking the user to paste them. State the report's date range and dimensions in the output so the numbers are reproducible. If either condition is missing, ask for the export as above, and add one tracking-plan item: "record holdout group as a GA4 user property", since that single change is what turns every future results run from a paste into a pull. The CRM stays the source of truth for *who was sent what*; this only reads outcomes, it never writes anywhere.

## Step 2 — Validate before judging (the gate)

Apply measurement.md's honesty rules **before** any verdict:
1. **Power / uncertainty:** there is no fixed conversion count that clears this gate. Use the power/MDE computed at design time (the journey's `volume_note`) or the experiment platform's calculation; if neither exists, report the confidence interval or say plainly that the difference is within noise. A result that can't detect the planned effect is capped at "insufficient data — extend window / pool / keep running", regardless of how bad the lift looks. Shrinking the control is not a remedy (it widens control-side uncertainty). Zero lift on an underpowered test means *unmeasured*, not *failed*.
2. **Window maturity:** results read before the outcome window has matured for the whole cohort (recovery 1–7d, activation 7–14d, winback 30–90d) are provisional.
3. **Contamination check:** ask whether holdout users could have been reached by an overlapping journey (portfolio conflict review names the overlaps).
4. **External factors:** price changes, PR spikes, seasonal peak (playbook Seasonality section) — flag if the window overlaps one; attributed numbers inflate on elevated baselines.
5. **Zero control conversions:** relative lift is undefined — report the absolute difference with both arms' counts, never "infinite" or "+∞%".

## Step 3 — Verdict per journey

**Choose the evaluator by measurement design** (measurement.md, "Evaluate by measurement design"):
- `holdout` → lift and iROI per measurement.md, **intent-to-treat** on the randomized eligible population: people assigned to treatment who were never delivered (no consent, bounce, capped) stay in the treatment count — never drop them from one arm only.
- `none_service` → operational outcomes / SLA and harm guardrails; the absence of a holdout is not a finding and never a reason to demote or kill.
- `pre_post` → a directional read with the confounders named; no keep/demote on statistical grounds.
- `none_low_volume` / `other` → the alternative the journey names, read with its stated limits.

**No control group on a marketing journey** whose design was not one of the above → `no verdict`: report the observed rate, say that it can't be attributed to the journey, and propose a holdout. If the results file's design differs from the journey JSON, read it by the design that actually ran and say so.

**"Powered"** below means the 95% interval of the absolute lift excludes zero, or, for a zero-to-weak reading, that the interval also rules out the smallest lift the brand would act on. Otherwise it is insufficient data.

For journeys that pass the gate, recommend exactly one of:

| Verdict | When | Consequence proposed |
|---|---|---|
| **keep** | holdout: positive lift, iROI ≥ 0 · service: outcomes/SLA on target, guardrails clean | none; next review date |
| **promote** | strong lift + blocked depth upgrades exist | raise priority / build the branched version |
| **demote** | measured (powered) zero-to-weak lift on a P0/P1 | drop one priority level in the *brand's* portfolio (playbook defaults stay untouched — they are sector knowledge, not this account's results) |
| **kill** | powered negative lift or guardrail breach (unsubscribe/complaint ceiling) | pause now, redesign or retire |
| **fix-copy** | journey lift fine, but one variant/step clearly underperforms its sibling | rewrite that step via `lifecycle-copy`, log the losing strategy |

**Materiality, not just direction, gates "keep"** (holdout designs). "Positive lift, iROI ≥ 0" is a direction check, not a size check — a lift of +0.1% with iROI barely above zero is statistically a win and economically noise. Before a **keep** verdict, state the lift's practical materiality against the brand's own sense of a meaningful move (or, absent one, iROI comfortably above zero, not just non-negative). A positive-but-trivial result is still reported honestly — never demoted to "insufficient data," it *was* measured — but labeled `keep — marginal` rather than a plain `keep`, so a later portfolio review doesn't read it as equivalent to a strong win.

**An underpowered result with a large observed effect is not the same finding as an underpowered result with a small one**, even though Step 2's power gate caps both at "insufficient data." When the observed lift is large (well above the MDE the test was sized for) but the gate hasn't cleared, say so explicitly — `insufficient data, but observed effect is large (+8%) — worth extending the window before assuming null` — rather than the generic caveat alone. This doesn't change the verdict (the gate still holds; a promising underpowered result is not a "keep"), but it changes what gets prioritized for a follow-up run, which is exactly what keeps a real signal from being deprioritized the same way as a flat one. (The failed-strategies log already excludes underpowered results by construction — Step 4 logs only *powered* failures — so this distinction is about follow-up prioritization, not a log-correctness issue.)

Guardrail breaches (unsubscribe/complaint over ceiling) override everything — recommend pause even on positive lift.

**Before a demote/kill verdict on borderline or zero overall lift:** check whether lift holds in any major segment the data supports (RFM tier, acquisition channel, platform, **and trigger context — the journey's first-instance vs repeat-instance entrants behave differently**, and pooling them can hide a real win in one). A real win in one segment can cancel against a loss in another and read as "no difference" in aggregate. Segment reads are **exploratory**: they name a lead for a future pre-registered test, never a declared winner, and never override the overall verdict. Segment groups are smaller than the overall test by definition, so the power gate (Step 2, rule 1) applies per segment too.

## Step 4 — Write the memory

Three files under `output/<project>/` (gitignored; linked from the brand config):

1. **`results-log.md`** — append one row per verdict: date, journey id, measurement design, window, participants and conversions per arm (assigned, not just delivered), absolute and relative lift (or the design's operational outcomes), iROI where defined, verdict, decision taken by user.
2. **`failed-strategies.md`** — append an entry for (a) **powered failures** (power gate passed, lift negative/zero) or (b) **guardrail-class absolute signals** (complaint, suppression trigger, unsubscribe spike) which are exempt from the sample gate but must be labeled `guardrail-class` with the n stated honestly. Format: `segment | journey/pattern | strategy label (from copy metadata) | what failed | evidence class | status`. This is a **do-not-repropose list**: `lifecycle-journeys` and `copy-writer` must check it and not offer the same strategy to the same segment again. Entries carry evidence so a human can overrule; the log recommends, it doesn't legislate.
3. **`winning-strategies.md`** — the positive counterpart: append an entry when a hypothesis is **confirmed** (a `keep`/`promote` verdict where the copy metadata's hypothesis held, or a `fix-copy` verdict's surviving sibling variant clearly won). Same format as failed-strategies: `segment | journey/pattern | strategy label (from copy metadata) | what worked | evidence class | status`. This is a **prefer-this-precedent list**, not a do-only-this list — `copy-writer` treats a matching entry as a starting-point hint for one variant, never as a reason to stop testing genuinely different angles for the other.

## Step 5 — Feed forward

- Tell the user which blocked journeys/depth upgrades the results now justify prioritizing (tracking plan cross-reference).
- If a hypothesis from the copy metadata was confirmed/refuted, say so explicitly — that is the entire point of labeling variants with hypotheses.

## Never do

- Never auto-demote or auto-delete — recommend with evidence, the user decides.
- Never judge an underpowered test (gate rule 1) or edit sector playbooks/lexicons based on one account's results.
- Never prescribe a fix without naming the layer the diagnostics indict: strong clicks + weak conversions usually indicts the surface AFTER the message (landing page, checkout, form) — rewriting copy for a downstream funnel problem is the wrong surgery. Strong opens + weak clicks → content/CTA; weak opens → subject/timing/list.
- Never fail a service/transactional journey for having no holdout, and never report relative lift as "infinite" when the control had zero conversions.
- Never read a diagnostic (open rate) as a primary result — a great open rate on zero lift is a well-performing message inside a worthless journey.
- Never let the failed-strategies log silently veto without saying so — when the engine skips a strategy because of the log, it states which entry caused the skip.
