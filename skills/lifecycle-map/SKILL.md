---
name: lifecycle-map
argument-hint: "[event-inventory-file]"
description: Map tracked events to lifecycle stages (acquisition/activation/engagement/revenue/retention/winback) and derive the funnel skeleton. Use after lifecycle-connect, or when the user says "map my events", "event haritala", "funnel çıkar", "hangi stage'ler eksik".
metadata:
  version: 0.4.3
  category: data
  updated: "2027-01-02"
---

# Lifecycle Map — Event → Stage Mapping

Turn the event inventory from `lifecycle-connect` into a stage map and funnel skeleton. This is what makes journey eligibility computable.

## When NOT to use this

- **No DQS or event inventory exists yet** — there is nothing to map; run `lifecycle-connect` first.
- **The question is whether a specific automation should be kept, changed, or killed** — that's `lifecycle-audit` (structural review) or `lifecycle-results` (outcome-based), not this skill.
- **The need is an audience query for an already-designed journey** — that's `lifecycle-audience`. This skill produces the stage map and funnel skeleton, never a runnable query.

## Procedure

0. **If `output/brands/<brand>.md` has `verticals` set:** tag every event to a vertical via `event_prefix` match first — mechanical name-prefix matching, done before any stage classification. This determines which industry playbook's funnel table and "Event expectations" apply to that event in step 1. An event matching no vertical's prefix falls back to the primary industry, flagged `unclassified-vertical` — batch it into the same question as unmappable events (step 3).
1. **First, check for a prior pass:** if `output/<project>/event-analysis.json` exists (written when `lifecycle-connect` spawned `event-analyst` for a 50+ event inventory earlier in this same run), its Mapped/Assumed/Unmapped classification is a draft, not a discard-and-redo — confirm or override it below rather than reclassifying every event from zero. Two independent classification passes over the same event risk landing on two different stages for it — treating the first pass as the starting point removes that risk instead of hoping both agree. Absent the file (inventories under 50 events, classified inline by `lifecycle-connect` itself, or no prior connect run), load the mapping sources fresh, in lookup order:
   - `${CLAUDE_PLUGIN_ROOT}/knowledge/event-taxonomy/ga4-recommended-events.md` (exact + alias lookup)
   - the active industry playbook's funnel table (the event's own vertical's playbook, for multi-vertical brands)
   - `${CLAUDE_PLUGIN_ROOT}/knowledge/event-taxonomy/stage-mapping-rules.md` (heuristics for unknowns — apply its rules 1→5 in order)
2. Classify every event from the inventory. Track WHICH rule classified each one.
3. Batch unmappable events into a single question to the user (max 10, best-guess pre-filled). Continue with what is mapped; mark dependent outputs provisional.
4. Build the funnel skeleton: order the mapped events along the industry playbook's canonical funnel (one skeleton per vertical, for multi-vertical brands); note observed drop-off between steps if T1 volumes exist — and flag, don't silently build past, any step whose volume **exceeds** the previous step's, when users can only reach it through that step (`add_payment_info` above `begin_checkout`; not `view_item` above `view_item_list`, since product pages have other entrances). An inverted funnel means a mapping error or a data-integrity problem, not real user behavior; report it as a finding rather than presenting the funnel as if the numbers were trustworthy.

## Output (exactly the contract from stage-mapping-rules.md)

1. **Mapped table** — event | vertical (multi-vertical brands only) | stage | source rule | 90-day volume (if known).
2. **Assumed mappings** needing user confirmation (aliases + medium-confidence heuristics).
3. **Unmapped events** — asked or pending, including any `unclassified-vertical` events.
4. **Stage coverage summary** — six stages, events per stage, and the **blind stages** (zero events) called out explicitly. Blind stages are a first-class finding: they directly limit the journey portfolio. One summary per vertical for multi-vertical brands — a blind stage in one product line shouldn't be hidden by coverage in another.
5. **Funnel skeleton** — ordered steps with events, plus a Mermaid `flowchart LR` of the funnel. One funnel per vertical for multi-vertical brands.
6. **`output/<project>/stage-map.json`** (machine-facing; read by `scripts/eligibility.py` and the cache): `{tier, sector, dqs, volume_capped, events: [{name, canonical, stage, mapping: mapped|assumed|unmapped, signal_source, usable: true|false|null, note?}], attributes: [{name, available: true|false|null, note?}]}`. `name` is the event exactly as the user tracks it; `canonical` is the standard name it stands for (`sepete_ekle` → `add_to_cart`, `order_completed` → `purchase`), the vocabulary the patterns' `required_events` use. Set it on every event that has a standard equivalent, the same value as `name` when they are equal; without it a correctly mapped custom event reads as missing and its journeys come out blocked. For a sector event (`quote_started`, `lesson_complete`) write the playbook's own event name; `eligibility.py` applies the playbook's `event_stand_ins` itself, so never write a stand-in as `canonical`. An alias stays `mapping: assumed` until the user confirms it, then becomes `mapped`. `dqs` is the score from `lifecycle-connect` (null at T3) and `volume_capped` is true when the DQS volume rule caps depth at standard; `finalize_run.py finish` fails a journey that claims a higher DQS, another tier or a deeper class than these. `usable` is `true` only when the event's required params (the pattern's `required_attributes` plus the item/value/transaction parameters its blueprint reads, e.g. `items` and `value` for cart patterns) were actually checked on a sample and are populated, `false` when they were checked and are mostly missing (say which in `note`), and `null` when they couldn't be checked (aggregate input). Never set `true` because the event name exists; an unchecked event is `null`, which makes the patterns that need it `unknown`, not eligible.

## Common Pitfalls

**Pitfall 1: A quiet best guess when no rule fires.**
Symptom: an ambiguous event like `interaction` or `activity` lands in "engagement" with no rule citation next to it.
Consequence: directly violates CLAUDE.md rule 7, and every downstream artifact — funnel skeleton, journey eligibility — inherits an invented data point wearing the confidence of a real classification.
Fix: track which rule classified each event as you go; anything that fails all three sources goes into the unmappable batch for the user, never a silent placement.

**Pitfall 2: Winback assigned to an event instead of left as an absence.**
Symptom: a `re_engagement_click` or similar event gets mapped directly to the "winback" stage because its name matches.
Consequence: contradicts this skill's own rule that winback is defined by absence (a dormancy window), not by any event — the mapping looks reasonable and breaks a rule stated two sections up.
Fix: map the click event to whichever active stage it actually represents (typically a reactivation-trigger response), and leave winback defined by the dormancy threshold elsewhere in the pipeline.

**Pitfall 3: An inverted funnel presented without comment.**
Symptom: the funnel skeleton shows a later step with more volume than the step before it, and it goes out in the report as-is.
Consequence: reads as real user behavior to whoever consumes the funnel, when it is far more likely a mapping error or a tracking defect — journeys sized off it inherit a broken premise.
Fix: this skill's own step 4 already requires flagging this — treat a clean-looking funnel with no inversion note as unverified, not as evidence none occurred, and check before presenting.

## Never do

- Never silently guess a stage for an event that fails all rules (CLAUDE.md rule 7).
- Never map an event to `winback` — winback is defined by absence, not by an event.
- Never claim a revenue stage is covered on `revenue-intent` events alone; say "intent only — no true conversion event".

## Store the assessment for reuse

After `stage-map.json` is written and `finalize_run.py start` has opened the run (it prints the run id), store this fresh assessment: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/run_cache.py" store output/<project>/_cache --input <file> --sector <sector> [--brand <brand>] --run-id <run-id> --files output/<project>/data-assessment.md output/<project>/stage-map.json`. The next run with the same input, code, rules and sector reuses it as a labelled cached assessment (see `lifecycle-connect` Step 0). Live pulls are not stored.

**Non-interactive runs:** an event no rule maps stays `unmapped` in `stage-map.json` (never guessed, CLAUDE.md rule 7), is listed in the dossier as an open question, and makes the patterns that need it `unknown`.
