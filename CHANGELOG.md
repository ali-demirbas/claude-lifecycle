# Changelog

All notable changes to this project are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows [SemVer](https://semver.org/).

## [Unreleased]

## [0.4.3] - 2027-01-02

### Fixed
- **Sector events open their journeys.** An insurer tracking `quote_started` and `policy_purchased` saw every P0 journey as blocked, because the patterns ask for `add_to_cart` and `purchase`. Playbooks now carry `event_stand_ins`, and a test checks that each playbook's must-have events open all its P0 journeys.
- **Redesigning one journey no longer drops the others unannounced.** `finalize_run.py start` names the journeys that leave the folder, and the single-journey path keeps them. Files of an interrupted run are really archived.
- **Hand edits are not lost silently.** `finish` says when sections 5 or 8 of a journey doc were edited by hand, and saves the edited copy.
- **`finish` shows the real failures.** Open items are no longer labelled FAIL, and anything cut from the list is counted.
- **Runs without data work.** The stage map for that case is described, and an empty event list no longer rejects every event.
- **The discount limit catches more wording** ("Sepette %50!", "50% cheaper", "yüzde elli", "buy 1 get 1 free", and offers in a step's intent) and no longer rejects "%100 pamuk".
- **Copy checks:** broken placeholders, promotions inside transactional messages, SMS fallbacks without an opt-out, and unknown field names are caught. A transactional SMS no longer needs a marketing opt-out.
- **Journey checks:** a trigger that is also an entry exit, a decision with no route for one answer, and email opens under other names are caught. A consent exit no longer has to be in the analytics inventory. Fewer sends than the pattern's usual minimum is a warning.
- **Portfolio checks:** journeys for everyone count once in an overlap; a registry row must match its journey file.
- **Input files:** GA4 "Date hour and minute", two-digit years, short time zone offsets on Python 3.9, late quoted fields and a trailing blank line are accepted. 1970 dates are refused. Personal data in a parameter is pointed out.
- **Canvas:** timing reads "3 days after “First task”" instead of an internal id, the "unmeasurable" branch keeps its own label, long event names stay inside their card.
- **Copy page:** line breaks, reviewer notes and character counts display correctly.

### Changed
- **Rules brought up to date:** reference price in the EU and Türkiye, MERSİS number in Turkish commercial messages, US opt-out rules from 25 November 2026, no alphanumeric SMS sender in the US and Canada, no WhatsApp marketing templates to US numbers, Outlook.com authentication, 48-hour unsubscribe.
- **Audience SQL:** `item_id` is read from `items`, RFM tiers keep equal customers together, `(not set)` orders are left out.
- **Results:** "keep" also needs an interval that excludes zero; "powered" is defined; a journey without a control group gets "no verdict".

### Note
- Copy pages and canvases built with an earlier version fail the template drift check. Rebuild them.

## [0.4.2] - 2026-12-30

### Fixed
- **Brand settings reach the journey design.** The context bundle looked for the brand file inside the plugin, not in `output/brands/`, so the discount cap, tone and banned words were left out while the script reported success. It now finds the file from the run folder and stops if a named brand has none.
- **A changed brand file no longer returns the old cached assessment** (same cause).
- **GA4 reports with time columns are accepted.** "Average engagement time per session" was read as a date and the file was rejected.
- **Common date formats are accepted:** `01.12.2026`, `12/25/2026`, `Dec 1, 2026`, `1 Aralık 2026`. A column that could be day-first or month-first is flagged for a question; one that mixes both is refused.
- **Journeys can be added to an existing portfolio** with `finalize_run.py start --keep`; before, the existing journeys were archived and the run failed.
- **The write hook ignores other projects' files.** An unrelated workflow JSON, `portfolio.json` or `dossier.md` under an `output/` folder was reported as a violation.
- **Custom event names count.** The stage map carries the standard name (`canonical`) next to the tracked one, so `sepete_ekle` satisfies `add_to_cart`.
- **The full schema check runs everywhere.** It needed a Python package the install steps never mentioned; without it, invalid values passed. The check is now built in and compared with that package in CI.
- **No language is assumed.** The language setting defaulted to Turkish; empty now follows the user.
- **The copy stage is closed properly.** The reviewer's verdict is written into each copy doc, `finish` runs again after copy, and unreviewed copy fails the run.
- The copy skill no longer asks writers for a canvas file their own instructions forbid.

## [0.4.1] - 2026-11-14

### Fixed
- **Moving from `claude-lifecycle`:** the README now says to remove the old marketplace too; without that the new name is "not found in marketplace".
- **Stage skills no longer ask for approval on every call.** The `allowed-tools` lines added in 0.4.0 made each skill call itself need permission, so they are removed.
- **Plugin settings on CLIs that do not fill them in:** a literal `${user_config.…}` is treated as unset, with the defaults applied.
- **The write hook** no longer reports a portfolio written before its journeys as a violation.
- The write hook also watches the folder set as `output_dir` in the plugin settings.
- CI also validates `plugin.json` on its own. The evals guide names the new router.

### Note
- Canvases built with 0.3.0 fail the template drift check, because the renamed text is part of the fixed template. Rebuild them with `scripts/build_canvas.py`.

## [0.4.0] - 2026-11-14

### Changed
- **The plugin is now `lifecycle-journey-builder` ("Lifecycle Journey Builder").** Current Claude Code versions refuse plugin names that start with `claude-`. Skills are called as `/lifecycle-journey-builder:lifecycle`. If you installed `claude-lifecycle`, uninstall it and install the new name (README, Install). The repository URL is unchanged.
- **Rules reach installed users.** A plugin-root CLAUDE.md is not loaded after install, so the session-start hook now carries the twelve non-negotiable rules; a test keeps the two lists in step.
- copy-reviewer and event-analyst run on a lighter model; journey-architect has a turn cap. Skills that run the bundled scripts pre-approve them.

### Added
- **Validation on write.** A hook runs `scripts/validate_output.py` whenever a journey JSON, portfolio, copy doc or dossier under `output/` is written. A violation comes back to Claude as feedback to fix before continuing; an unverified result comes back as a list to show the user.
- **Plugin settings** asked once at install: brand, output folder and language. The router skips those questions when they are set.
- A one-minute demo GIF at the top of the README, and `docs/directory-submission.md` with the listing fields, privacy statement and pre-submission check.
- CI runs `claude plugin validate .`.

## [0.3.0] - 2026-11-10

What changes for users is below. Migrating existing outputs: [docs/migration-0.3.0.md](docs/migration-0.3.0.md). Every fixed defect, with where it lived and the test that catches it: [docs/audit/0.3.0-findings.md](docs/audit/0.3.0-findings.md).

### Changed — journeys are now checked for timing, frequency and exits, not just shape

- **Journey JSON schema 2.0.** A journey is a node graph: one entry, sends, decisions and exits, linked by id. The old format was a flat step list plus a display-only tree.
  - Every send names what its wait is measured from: entry, a named earlier node, or an event/attribute date with a declared relation to entry. Calendar times carry a timezone.
  - In 0.2.0 the same waits could be read as 30 days or 82 days, and real runs did both.
- **Decisions are explicit.** Each one reads a single signal with its source, inside a window, and routes separately for "occurred", "not occurred" and **"can't be measured"**.
  - Missing data is never read as "didn't happen", and never as disinterest.
  - An email open is no longer accepted as a branching signal. Five branches in real 0.2.0 outputs relied on one.
  - Mutually exclusive paths are separate branches, so their waits are no longer added together.
- **Frequency is computed, not trusted.**
  - The validator builds every path's timeline and counts the worst load per channel inside any rolling 7 days.
  - It adds every journey a user can be in at once, plus existing journeys the user declared.
  - A journey's declared weekly count is checked against that number. A real 0.2.0 run declared 2 emails a week for a journey that sends 4, and passed. When existing journeys are unknown, the result says frequency is verified within the portfolio only.
  - Portfolios state what happens at a breach: defer, skip or priority.
- **Exits are re-checked before every send**, not only at entry: conversion, consent withdrawal and pattern-specific stops. Re-entry states its cooldown and what a repeated trigger does while an instance is running. Handoffs suppress queued sends and can't loop without a cooldown.
- **Measurement is a design, not a fixed 10%.** Each journey states its primary outcome and window. A holdout states its consistent per-user assignment, what the control doesn't receive, routine communications per group, contamination risks and what the volume can detect. Without a holdout, the journey gives the reason and the alternative. Service and transactional journeys aren't held out like marketing.
- **Three validator outcomes: error, warning, unverifiable.** A critical unverifiable item (unknown timing, unknown existing journeys, event existence not checkable) exits with code 3 and is never reported as passed. Results carry the validator and schema versions.
- **A broken canvas is never a deliverable.** build_canvas refuses an invalid journey and writes nothing; the validator fails an empty canvas. The validated JSON and markdown remain the output.
- **All 29 patterns follow one contract** ([docs/pattern-contract.md](docs/pattern-contract.md)). Each states:
  - signal sources, and signals that aren't enough on their own;
  - entry and exit conditions checked before each send;
  - re-entry rules;
  - anchored step blueprints with no open-based branches;
  - timing and channel fit;
  - frequency and overlap;
  - the measurement approach;
  - what to do when data is missing.
  - Notable rule changes:
    - The post-purchase review request no longer depends on a private rating, so there is no review gating.
    - Closed channels are never reopened automatically; re-permission comes only from the user.
    - Cross-sell ranking runs only once the brand has configured data-sufficiency thresholds; there are no invented universal minimums.
- **Starting the pipeline asks once.**
  - Scope, breadth and the facts that change correctness are asked in one start message: channel consent, existing communications, what key dates mean.
  - Safe preferences take stated defaults.
  - Journeys built while a correctness fact is still missing are delivered as drafts, separate from journeys ready to implement.
- **Copy has two named modes:** full, and quick draft (P0 only, one review pass, labelled as a draft). The mode is never switched silently.

### Fixed — fifth audit, seven independent reviews (`docs/audit/0.3.0-audit5.md`)

- The previous fix round broke install mode (`${CLAUDE_PLUGIN_ROOT:-.}` is not substituted by the CLI) and over-reached in places (open and promotion detection, back-to-back reentry, the canvas merge stub, tooltips, the input gate); all corrected.
- Copy checks cover range limits, minimums, word-form discounts, Turkish headings, emoji, SMS opt-out and shorteners, HTML; the copy canvas is generated from the reviewed doc.
- A portfolio registry schema; caps can only tighten; overlaps are validated and assumed when undeclared; registry-level consented channels.
- `finish` checks each journey against the run's own data assessment and needs the dossier; `all` skips archives and checks the canvases.
- Evals reject stale outputs and unknown keys; results cases run the results skill.
- English runs get an English canvas; brand configs live in `output/brands/`; a working install via `.claude-plugin/marketplace.json`.
- Knowledge: some 60 pattern, compliance, taxonomy, SQL and measurement corrections.

### Fixed — third audit, eight independent reviews (`docs/audit/0.3.0-audit3.md`)

60 confirmed findings fixed, each with a regression test unless it is guidance text. The ones that change what the engine lets through:

- **Consent and caps in the validator.** An empty `allowed_channels` list means nothing is consented; a missing one is unverifiable, never a silent pass. The consent exit must be the closing event from the system of record, and a re-grant reopens a channel only as an authoritative event or attribute read, never a click, and only on the branch whose `when` occurred. A marketing journey whose sends are all labelled service fails; a promotional intent under a service or transactional label is marketing whatever its label. A frequency breach that holds on the known send times is an error even when other sends have no computable time; the 1-push-per-day cap is enforced; two back-to-back instances without a cooldown are counted; a marketing push calendar-anchored inside 22:00–09:00 fails; an event named like an open is an open; a marketing journey can't declare `none_service` measurement.
- **Portfolio mode** now surfaces every member journey's own violations instead of reading only its load.
- **Canvas.** Journey data can no longer break out of the embedded script block or land unescaped in an HTML row; composite signals, in-app nodes, merges, delivery, deadlines, recipient roles and handoffs render; Turkish labels replace raw enums; the guardrail label no longer collides with the holdout tooltip.
- **Run bookkeeping.** A validator crash, a failed canvas build or a corrupt journey is a failed run, not a pass; scope ids and run ids are checked; `_meta.json` is archived.
- **Input gate.** Non-UTF-8 files fail cleanly, every cell is scanned for instruction-like content after Unicode normalization, BigQuery timestamps parse, `;`-delimited exports are read.
- **Evals.** Escaped quotes in `expected.yaml` decode, so three cases that could never pass now can; an empty run is not a pass.
- **Install mode.** Script calls use `${CLAUDE_PLUGIN_ROOT:-.}`, so the code gates run when the plugin is installed rather than opened as a repo. The session hook uses the shell form every CLI version accepts.
- **Instructions.** The canvas is built by `finalize_run.py finish` from a `_meta.json` in the user's language; the dossier is written before `finish` so it is validated; the assessment is written to disk and cached; the dossier records scope, provenance and non-interactive assumptions.
- **Patterns and knowledge.** Scale-aware NPS/CSAT routing, quiet-hour release without a 09:00 burst, declared exit events everywhere, acknowledged handoffs, corrected windows and arithmetic, no dashes in lexicon example copy, audience SQL trailers the validator requires.

### Fixed — closure evidence for the external review

The fixes are now proven per finding, not by the suite's pass count. `docs/audit/0.3.0-closure-evidence.md` lists, for every finding, the changed files, the fixed behavior, the regression test and whether that test fails on the pre-fix code. Writing it surfaced gaps, now fixed:

- **Withdrawn channels (A02).** A re-grant used to reopen every withdrawn channel, and an unsubscribe or withdrawal event counted as a grant. A channel now reopens only after a positive, authoritative grant for that same channel (new optional `signal.channel`).
- **Review gating (A01)** is checked in code: a review request reached by only some branches of a score decision fails.
- **Short trials and short dunning grace (A03, A04).**
  - The patterns' short shapes failed their own `depth_range`; the lower bounds are now 1 and 2.
  - The trial end range is scoped to the runway band the journey is built for.
  - Runway fixtures for each band are in the suite.
- **The SQL regression test (A18)** now runs the doc's own SQL, so a regression in the doc fails it.
- **Pattern normalization (A25).** Channel names and the cooldown form are actually checked, as the contract said they were.
- **New tests for A20 and A32.** `reliability: partial` and `activation unverified` are accepted; two runs started in the same second get distinct ids.
- **The canvas default holdout tip** no longer states the "~200 conversions" rule (A15).

### Changed — single-journey path and run bookkeeping in code (speed and tokens, not yet measured)

- **Single-journey path.** "Just the abandoned-cart journey" now builds that journey, not a portfolio, and the output says that portfolio coverage and other journeys' eligibility were not reviewed. Every correctness check still runs:
  - event and attribute sufficiency for that pattern;
  - consent per channel and purpose;
  - exit conditions before each send;
  - timeline, branches and frequency on every path;
  - overlap with the existing communications the user declared (an unknown load is recorded as unknown, never as zero);
  - measurement design and ready/draft.
- **`scripts/eligibility.py`.** The mechanical eligibility pass. An event counts only when the stage map says it is confirmed and usable; otherwise the pattern is `unknown`, never eligible. T3 patterns are `playbook-recommended`. `lifecycle-map` now writes `stage-map.json` for it.
- **`scripts/finalize_run.py`.** Archives the previous run and opens a unique run id. At the end of the run it:
  - renders the mechanical doc sections from each journey JSON;
  - refreshes the registry's mechanical fields while keeping the model's judgment fields;
  - validates everything;
  - builds the canvas only when nothing failed;
  - writes the manifest with sha256 for every delivered file.

  It never edits a journey's design, and files outside the run's scope can't leak in.
- **Smaller agent bundle.** The bundle carries a schema digest generated from the canonical schema plus one passing example, instead of the raw 10.8k-token schema: about 24k → 18k tokens per journey. A test fails if any schema field, enum value or key condition is missing from the digest.
- **`scripts/run_cache.py`.** Reuses a previous run's assessment and stage map only when the input file, analysis code, mapping rules, DQS rubric, patterns, schema, sector files and brand config are all unchanged. A reused assessment is labelled as cached, never as freshly validated. Consent, campaigns and feed freshness are re-checked every run.
- **Validator `--timeline --quiet`.** One call returns the problems plus one line per path.
- **`scripts/measure_run.py`.** Per-stage wall-clock, turns and tokens from a session transcript, counting each API message once. `run_evals.py --persist` keeps the transcript for it.
- **Not done:**
  - `omitClaudeMd` on plugin agents. Tested on the installed Claude Code 2.1.117, it had no effect: a canary in CLAUDE.md was still visible.
  - Effort and model per role. These wait for a quality-checked paid comparison.

### Changed — after an external review of this release

All 32 findings were reproduced against the real validator, then fixed or classified; see [docs/audit/0.3.0-findings.md](docs/audit/0.3.0-findings.md) for each one and its test.

- **Contract:**
  - closed channels (`withdrawn_channels`), opened only by an authoritative re-grant on the same path;
  - consent exits, caps and measurement follow each send's purpose, so a marketing upsell inside a service journey no longer escapes them;
  - `instance_key` with same-instance and channel-scoped exits (paying invoice A doesn't stop invoice B's dunning; an email unsubscribe doesn't end consented push);
  - `readiness` + `open_items` stored in the journey file;
  - in-app delivery at the next session with an expiry, and deadlines on hard-date notices;
  - date ranges for dates whose distance from entry varies;
  - composite `any_of`/`all_of` signals that never read missing data as false;
  - non-negative elapsed durations and real IANA time zones;
  - schema-2.0 files can't also carry legacy `steps`/`flow`.
- **Patterns:**
  - no review gating anywhere;
  - save offers react to cancel intent only;
  - a sunset choice is the recorded preference, not a click;
  - winback is email by default;
  - short trials, short grace periods and late renewals have explicit runway rules;
  - abandoned-cart drops its late push (push only for intent under 24h);
  - all 29 patterns instantiate into a valid journey.
- **Measurement:**
  - no "~200 control conversions" rule and no "reduce the holdout" remedy;
  - iROI per population with contribution margin;
  - results and audit choose the evaluator by measurement design;
  - zero-control lift is undefined, never infinite.
- **Data:**
  - reliability checks report checked/failed/unavailable (`reliability: partial`);
  - aggregate input makes activation unverified, not blocked;
  - BigQuery export, User-ID and CRM addressability are separate questions;
  - insurance scores claims only on claimants.
- **Channels:** real GSM 03.38 tables for SMS (lowercase ç forces UCS-2; extension characters count 2); WhatsApp per-message pricing; iOS and Android push permission described separately.
- **Outputs:**
  - the copy canvas must carry exactly the reviewed text;
  - merges read the run manifest;
  - run ids are unique to the second;
  - export reads the JSON;
  - the shipped copy example passes today's rules.

### Added

- **3 patterns:**
  - `renewal-reminder`: a service notice that counts down to the real renewal date and branches on auto vs manual renewal;
  - `cancellation-winddown`: confirms the end date, includes a pause variant, and starts win-back only after access ends;
  - `unengaged-sunset`: fewer messages before none; a sender-side suppression, which is not a consent withdrawal.
- Rules adapted from the author's own journey library into 25 patterns, rewritten, with each source recorded in [docs/audit/0.3.0-pattern-provenance.md](docs/audit/0.3.0-pattern-provenance.md).
- `validate_output.py timeline` (each path's send times and worst 7-day load), 41 acceptance tests, `journeys_validate` eval assertion.
- 3 comparison scenarios (`evals/cases/43–45`). `run_evals.py` now records input/output/cache tokens, per-model usage, the plugin version and a run label.
- Event taxonomy entries for subscription lifecycle and control signals (consent withdrawal, order cancellation, low rating, support case, and others).

### Changed — cost

- Journey and copy agents write their own files and return a short receipt, so the orchestrator no longer re-types their documents.
- Each agent reads one context bundle built by `scripts/bundle_context.py` (only that journey's pattern and the rules it needs) instead of the orchestrator pasting ~10k tokens into every prompt.
- Copy runs the mechanical checks in code before the reviewer, so the reviewer judges tone and claims only.
- Fix loops stop after two rounds with a recorded diagnosis.
- The router recommends a fresh session for a long run.
- The bundle got larger (~18k tokens) because the 2.0 schema is the contract the agent must follow. Measured savings, if any, will be reported from the scenario comparison, not assumed.

### Fixed

- The shipped cart-recovery example branched on "step 1 not opened" and listed its two alternative value branches as sequential steps. It is migrated to schema 2.0.
- `CLAUDE.md` forbade a measurement section the journey template requires. The rule now applies to the canvas only.
- The router cited a CLAUDE.md rule that doesn't exist.


## [0.2.0] - 2026-09-28

The first release since 0.1.0. Everything below this block accumulated under Unreleased between July and September; the block itself is what closes the gap between designing a journey and trusting it enough to send.

### Added

- **`scripts/run_evals.py`: the eval suite now runs itself, and doubles as the end-to-end install test.** Each case runs in a fresh `claude -p --plugin-dir <repo>` process that enters through the `/claude-lifecycle:lifecycle` router exactly as an installed user would, with the case's `intake.md` standing in for the user's answers; the artifacts are then graded by `eval_check.py`, and cost, turns and pass/fail are appended to `evals/out/_runs.jsonl` for release-to-release comparison. Until now a human had to drive the pipeline by hand for every case, which is why five cases had never been run at all.
- **Data Reliability Gate** (`docs/data-quality-score.md`, wired into `lifecycle-connect`): a tag next to the DQS, never a sixth component. The DQS answers how much lifecycle capability the data supports; the gate answers whether this pull can be trusted (duplicate firing, parameter completeness, identity coverage ratio, timestamp integrity, consent-state freshness, anomalous event ratios).
- **`validate_output.py dossier`**: the run dossier's DQS line must carry the reliability tag, and T3 may only say `n/a` since it has no pulled sample to check. Also enforced in `all` mode.
- **Activation Preconditions** (`lifecycle-audience`): every audience states identity resolution, consent, suppression and frequency-cap enforcement locations, and ends in `activation_status: ready` or `conditional (<what to confirm>)`. **`validate_output.py audience`** fails an audience with no status or a bare `conditional`.
- **`lifecycle-results` pulls instead of asking for a paste** when GA4 is connected and holdout membership is recorded there, and adds the one tracking-plan item that makes that possible when it isn't.
- **Scheduled re-scoring guidance** (`docs/data-quality-score.md`): re-run `connect` monthly (weekly for mobile) and treat a DQS drop, a newly triggered gate, or reliability sliding to `degraded` as a tracking regression.
- `argument-hint` on the last four skills without one (audit, intake, journeys, map).
- README link to the author's Journey Library as a browsable gallery of patterns.

### Changed

- **Audience size vs. dry run**: a BigQuery dry run returns bytes processed, not a row count. Split into Validation A (dry run: syntax, cost) and Validation B (`COUNT(DISTINCT identity)`: size), with size expressed as a share of the eligible population where one is knowable.
- **Existing automations are classified by coverage overlap** (none / partial / substantial / equivalent) instead of a name match that deferred the pattern. A partial overlap is now a redesign-or-extend candidate.
- **T3 patterns are `playbook-recommended`, not `eligible`**: without data nothing is confirmed, so the state model is eligible / playbook-recommended / blocked / unknown.
- **The precedence order, concurrent-journey cap and entry gate are named as the portfolio's Contact Policy**, and a same-cycle tie (two journeys eligible before either has sent) now resolves by precedence order directly.
- **`lifecycle-results` separates direction from materiality**: a positive but trivial lift is `keep — marginal`, and an underpowered test with a large observed effect is flagged for a longer window instead of reading like a flat one.

### Changed

- **Every HTML output now speaks Lab UI, the visual language of the Lab pages on alidemirbas.com.tr, instead of three unrelated looks.** The journey canvas and the copy canvas were cream paper, Georgia headings, a terracotta accent and uppercase monospace labels; the report was slate and teal in Avenir; the landing page was cream and Georgia again. None of them matched each other or the site the tool is presented on. All four now draw from one kit: stone ink on white paper, the brand blue for what is chosen or actionable, one sans family, plain-case labels, rounded tiles and pill buttons. The journey canvas uses the site's own journey cards (a dark entry card with its Giriş pin, paper message cards with the channel colour along the top, the green decision card, wait and exit pills, orthogonal connectors with arrowheads, on a dot sheet), so a run's canvas reads as the same product as the journeys on the site. The copy canvas carries the same channel colour on each step card, so a step is recognisable across the two files.
- **`templates/lab-ui.css` is the one place the kit is edited; `scripts/sync_lab_ui.py` inlines it into every file that carries the `/* lab-ui:begin */ … /* lab-ui:end */` markers.** Outputs stay single self-contained files that render offline and request nothing third-party (Inter where it is installed, the system sans elsewhere), so the kit is inlined, not linked, and an inlined copy can drift. New `scripts/validate.sh` section 17 runs the sync in `--check` mode and fails on any stale copy.
- **The canvases keep their contract byte for byte where it matters.** The swappable regions, their markers and the `const JOURNEYS … ];` boundary are unchanged, so `build_canvas.py`, the skeleton check and every existing test pass untouched; the regenerated fixtures and demos differ from the templates only in their data (and, for the English demos, the language tag and the one `UI` block that now holds every interface word). A message step whose tag names a human route ("İnsan · CSM", "Human", "Support") now shows as its own channel instead of falling back to Email, the one rendering change beyond appearance.


### Removed

- **The vendor-specific export layer is gone: `adapters/` (`variables.py`, `durations.py`), `docs/crm-export-mapping.md`, and every named-tool reference across the repo.** The export itself stays exactly as it was — `lifecycle-export` still emits schema-valid JSON, Mermaid and CSV — but it now stops at the CRM-agnostic artifact instead of translating `{{snake_case}}` into a named tool's variable syntax and ISO 8601 waits into that tool's delay input. Two reasons, and the second is the load-bearing one. First, the mapping was an unverifiable claim: the adapters had five tests, all of them smoke tests ("the script runs", "an unknown tool is rejected"), and nothing anywhere checked that the syntax a mapping emitted was the syntax the destination actually accepts. Under rule 3 that is a fabrication with a test suite in front of it, and it fails in the worst way — the wrong filter or an off-by-one delay unit imports cleanly and ships as a working-looking journey. Second, a repo with no relationship to any of those vendors should not be publishing per-product integration tables it cannot keep current; whoever imports the JSON knows their own tool, and this engine does not. `lifecycle-export` now says so explicitly when a specific tool's format is requested. Quiet hours move with it: `knowledge/compliance/consent-and-quiet-hours.md` reframes enforcement as an import-time responsibility (the only place the real trigger timestamp and the user's timezone both exist) and requires every exported journey with a push/SMS/WhatsApp step to state that the window is unenforced until configured at the destination — a gap the operator declines to close, never one the deliverable quietly omits. The two earlier entries below that named those products are generalized in place: what shipped is still described accurately, without a repo that has no relationship to any of them reading like a list of supported integrations.

### Added

- **`.gemini/extensions/claude-lifecycle/` + `scripts/build_gemini.py`: the plugin packaged for Gemini CLI, generated from the same `CLAUDE.md`, skills and agents the Claude Code plugin ships — not a hand-maintained second copy.** A naive port (concatenate every `SKILL.md`, done) would have shipped two things that silently don't work in Gemini CLI: `${CLAUDE_PLUGIN_ROOT}` references, meaningless outside a Claude Code plugin install, are rewritten to `${extensionPath}`, Gemini CLI's documented equivalent — and, since a Gemini extension installed via `gemini extensions link` is a standalone bundle with no fallback to a repo checkout, `${extensionPath}/knowledge/…` only resolves if `knowledge/` actually exists inside the extension itself. The generator detects every directory the source content references (`knowledge/`, `templates/`, `scripts/` — auto-detected, not hardcoded) and copies it in wholesale; `docs/` is bundled file-by-file (`data-quality-score.md` only) rather than dragging in the published GitHub Pages site alongside it. The four agents' tool names (`Read`, `Grep`, `Glob`, `Bash`) are translated to Gemini CLI's vocabulary (`read_file`, `grep_search`, `glob`, `run_shell_command`) through an exhaustive map that fails the build on an unmapped tool rather than shipping a Gemini subagent whose tool call silently does nothing. Wired into `scripts/validate.sh` via `--check` so an edited skill, agent, or `CLAUDE.md` rule with a stale extension fails CI the same way a stale `docs/llms-full.txt` already does.
- **Every skill now carries a `metadata` block (`version`, `category`, `updated`), and `scripts/validate.sh` section 1 enforces it — skills were the one category whose frontmatter said nothing about the skill's own state.** Journey patterns, industries, lexicons, brands, channels and locale overlays all carry structured frontmatter the validator checks; skills carried `name` + `description` and nothing else, so nothing recorded which pipeline stage a skill belongs to or when it was last substantively revised — the two questions anyone evaluating an installed plugin asks first. `category` is a closed set (`router`, `intake`, `data`, `design`, `copy`, `qa`, `export`, `analysis`, `measurement`) validated with a `case` statement the same way `stage` and `trigger_type` already are, because an open category field drifts into eleven one-off labels, which is the same as having none. `updated` is deliberately **not** cross-checked against git: prose can be edited without behavior changing, so the date is a curated claim about the last substantive revision rather than a mirror of the last commit that touched the file. `version` is validated as semver and seeded at the plugin release each skill last shipped in. Verified against deliberately broken fixtures for all three failure modes (invalid category, `DD/MM/YYYY` date, missing block entirely) before confirming clean on real data.
- **New `scripts/validate.sh` section 14 resolves `${CLAUDE_PLUGIN_ROOT}` path references — 26 runtime file lookups that no check had ever seen.** Skills address knowledge files at runtime as `${CLAUDE_PLUGIN_ROOT}/knowledge/…`, which is a plain string inside backticks rather than a markdown link, so section 7's link checker never matched a single one. Renaming a knowledge file therefore left these pointing at nothing and failed only mid-run, inside a subagent, as a file the model quietly could not read and worked around — the worst possible place for a broken reference to surface. Verified by breaking one reference (`knowledge/chanels/`) and confirming the failure names file, line and target.
- **A `lint` job in CI running `shellcheck` over the validation scripts, and the 11 findings it surfaced are fixed.** These scripts *are* the validation layer, so a shell defect in them makes every other check unreliable — they are linted at default severity with nothing excluded. It is a separate job rather than another step in `validate`, so a shell defect is never reported as (or hidden behind) a content failure, and the two run in parallel.
- **`docs/index.html` is a real landing page instead of a 14-line demo redirect.** It was one paragraph and two links, so anyone handed the published URL rather than the repo saw nothing about what the engine does: the tier table, the eleven skills and the stage each belongs to, the install commands, and what the knowledge base actually contains are now on the page. Light and dark themes, wide tables scroll in their own container rather than the page body.

### Fixed

- **The published demo link in `README.md` was a live 404, and the check that should have caught it was skipping the entire class.** Line 31 pointed at `demo/iletisim-metinleri.html` while the file shipped in `docs/demo/` is `message-copy.html` (correctly, per rule 2: the demo run is English-facing, and only Turkish-facing artifacts take the Turkish file name). Section 7 skipped it because it starts with `https://`, treating this repo's own GitHub Pages URL as external — which is exactly how a published site ends up shipping a 404 that nothing in the repo can see. The section now resolves any link beginning with this project's own Pages prefix against `docs/`, deriving that prefix from `plugin.json`'s `repository` field rather than hardcoding it, so it follows the repo if it ever moves. Confirmed against the live site (404 before, 200 after) and by re-breaking the link to watch the new check fail.
- **`scripts/validate.sh` ran its entire suite against whatever directory the caller happened to be in if its initial `cd` failed.** The script sets `-uo pipefail` but not `-e`, so `cd "$ROOT"` failing was a silently ignored non-zero exit and every check below it then globbed an unrelated tree — reporting `ALL CHECKS PASSED` on files it never looked at, the one failure mode a validator must not have. Now `cd "$ROOT" || exit 1`.
- **Both markdown walkers descended into nested git worktrees, double-reporting every file.** A worktree under `.claude/worktrees/` is a second checkout of this same tree, so each finding appeared twice, and a stale copy could fail on a defect already fixed in the real one. Both walkers now prune any directory containing a `.git` entry, which covers worktrees and vendored clones generically rather than blacklisting one path.
- **Section 7 only checked links ending in `.md` or `.json`.** Every link to a template's `.html`, a diagram's `.svg`, a screenshot's `.png`, a script's `.py`, or a bare directory went unchecked — precisely the targets most likely to be moved or renamed, since no reader following prose ever clicks them. It now checks any relative target and reports `file:line` rather than just the file.

- **WhatsApp's header and button-label ceilings were silently unenforced — `scripts/validate_output.py` hardcoded a shadow copy of `knowledge/channels/*.md`'s own limits, and it never got updated to match.** `whatsapp.md`'s "Hard rules" declare header ≤ 60 chars and button labels ≤ 25, but the validator's `CHANNEL_LIMITS` dict only had a `body` entry for WhatsApp — a header or button field always came back `canon = None`, silently skipping the same Limit/Limit-Inflation check every other channel's fields get. `canonical_limit()` now calls `load_channel_limits()`, which parses every channel file's frontmatter `limits:` block live instead of duplicating it — the channel file is the only source of truth, so this class of drift can't recur. Also closed a second, previously *untested* gap found while verifying the fix: `templates/copy-output.md`'s in-app field set names `Primary CTA`/`Secondary CTA` explicitly, but no channel file declares separate limits for them (every channel declares one `cta` ceiling for both button slots) — `canonical_limit()` now falls back from `primary cta`/`secondary cta` to the channel's plain `cta` limit instead of returning unparsed. Both fixes are locked in with new regression fixtures (`bad_whatsapp_header_copy.md`, `bad_inapp_primary_cta_copy.md`).

### Added

- **`knowledge/channels/` gains a `_template.md` (the one `knowledge/` subfolder that didn't have one) and `scripts/validate.sh` coverage (the one channel-adjacent knowledge category `validate.sh` never checked, alongside brands last pass).** The template extracts the structure all 5 real channel files already share by convention (frontmatter shape, Hard rules, a structure-guidance section, a "when to prefer this channel" table) rather than inventing a new one, and states the actual test for when a new *message type* (rich push, a new in-app widget) is a section in an existing channel's file versus a genuinely new channel needing its own: does it need its own consent tracking and its own frequency-cap line in the portfolio conflict review? New section 9 in `validate.sh` checks required frontmatter keys, `name` matches filename, and the `limits:` block actually contains a parseable ceiling — verified against a deliberately broken fixture before confirming clean on real data.
- **`push.md`'s "Android varies" note now states the actual figure instead of gesturing at it.** Current sources (verified, not assumed stale) put Android's real title/body ceilings noticeably looser than iOS's (title ~65 vs ~40, body ~150-240 vs ~120) — the enforced limits stay at the iOS-conservative floor (this engine has no per-OS send-time targeting to justify a split, and writing to the tighter number never breaks on the looser platform), but the reasoning is now stated rather than left as an unexplained "varies."
- **`knowledge/brands/` gets schema validation — the one knowledge-file category `scripts/validate.sh` never checked.** Skills, journey patterns, industries, and lexicons all have required-key and cross-reference checks; brand configs (the actual per-client data every skill reads) had none, so a half-filled-out template — `tone: <2–3 adjectives>` left as the literal placeholder, a typo'd `industry:` pointing at a sector file that doesn't exist — would load silently and only surface as a confusing downstream symptom in `lifecycle-copy` or `lifecycle-connect`. New section 8 checks: required frontmatter keys present, `name` matches the filename, `industry` (and each declared vertical's `industry`) resolves to a real `knowledge/industries/` file, `channels_live` entries resolve to real channel files, and — the check that would have caught the motivating failure mode directly — no leftover `<placeholder>` token anywhere in frontmatter. Verified against a deliberately broken fixture (wrong name, bad industry ref, bad channel, unfilled placeholder) before confirming it passes clean on the real `demo-b2b-saas.md`; caught and fixed a real bug in the channel-list parser itself along the way (`tr -d '[:space:]'` was deleting the newlines between array entries, gluing `email`+`in_app` into one unmatchable token).
- **Two intake-whitelist answers had no persistence path in the brand config schema, contradicting the schema's own stated purpose.** `lifecycle-intake` always asks primary goal and product rhythm (per its own whitelist), and an existing brand file is supposed to mean "only genuine gaps get asked" — but neither field existed in `knowledge/brands/_template.md`, so both were silently re-asked every session regardless of brand-file history. `product_rhythm` is now a real persisted field (a stable business characteristic — a subscription box's cadence doesn't change quarter to quarter). `default_goal` also persists, but stays a pre-fill, never a silent carry-over: a brand's active priority can shift between engagements in a way tone or incentive policy shouldn't, so it's always re-surfaced for explicit confirmation, same "pre-fills, never replaces" principle already used for website-research and brand-voice-ingestion. `lifecycle-intake`'s own persistence section previously under-described what it writes (omitted `languages`/`markets` from its prose despite them being real template fields) — corrected to the full, accurate list.
- **Multi-vertical brands' known scope boundary is now stated, not silently implied.** `tone`/`formality`/`incentive_policy`/`channels_live` are company-wide even across verticals — already true, but previously left for a reader to infer from what the template didn't mention. Now one explicit sentence names the limitation and the extension point (a per-vertical override block) if a genuinely divergent-tone multi-vertical brand ever needs it — without speculatively building that extension now.

### Added

- **`copy-reviewer`'s banned-word check is now code-assisted, closing a false-negative gap check 1 already recognized but check 2 didn't.** Check 1 (character limits) delegates counting to `scripts/validate_output.py` on the stated reasoning that "code counts faster and more reliably than a model" — but check 2 (banned words) was a pure, unassisted LLM read of a fixed list against every variant and fallback, exactly the kind of exhaustive exact-match task a model is more likely to miss than code. `validate_output.py copy` now accepts `--sector <slug>` and flags every double-quoted literal term from the lexicon's "Banned outright" section and (for email specifically — the one channel with an equivalent section) the channel file's spam-word list, Turkish-casefolded, as a candidate for the reviewer to confirm in context — a `warn()`, not a `fail()`, since a hit can be a false positive (a term inside a longer unrelated word, or inside a required legal disclaimer). Building this surfaced and fixed a real bug before it shipped: a caps-lock Turkish banned word ("KAZANDINIZ") didn't match its lowercase lexicon entry ("kazandınız") because `tr_fold()` fixes İ's Unicode over-expansion but not the reverse ASCII-I-should-fold-to-dotless-ı ambiguity — a new `_banned_match_fold()` collapses i/ı for this comparison only, verified against a new regression test (`scripts/tests/run_tests.sh`) rather than left as an assumption. `copy-reviewer`'s LEGAL verdict is now explicit that it doesn't suppress ordinary FIX findings on the same block. Two smaller additions: a required-fix instruction must name what to write (cite the passing alternative), not just what's wrong; and a borderline naturalness FIX — the checklist's own admittedly least-countable check — gets the same "two judgments to gate" second-pass discipline `evals/rubric.md` already uses elsewhere, balancing the checklist's skeptical-by-default posture against over-rejecting copy that's actually fine.

### Added

- **`copy-writer`/`copy-reviewer` gain a cross-channel voice-cohesion check, closing the one dimension tone calibration never covered.** Tone is already indexed by sector+stage (the lexicon) and by language (the locale overlay), but never by channel — yet email's fuller register and push's 120-character terseness are genuinely different formats, and nothing checked whether a journey moving the same persona through email → push → email still reads as one brand rather than sounding like a different company per channel. Prevention lands in `copy-writer` (a new step 6: read your own blocks in step order, as the user receives them, before returning); detection lands in `copy-reviewer` (a new whole-document pass run once after the per-block checklist) — split the same way the rest of this pair already divides labor, since a single pass checking its own output is a weaker guarantee than an independent adversarial one. Separately, the existing winning-strategy precedent (already informs one variant's starting angle) now explicitly extends to a specific wording that worked, not just an angle label — still re-checked against the current lexicon before reuse, so a phrase that worked for one segment can't smuggle past a banned-word list on precedent alone.

### Added

- **`journey-architect` gains a post-generation self-check, and now reads two sections of its own reference files it was silently skipping.** Every one of the 26 pattern files carries a "Common mistakes" section naming that pattern's specific failure modes (e.g. abandoned-cart's "discounting in step 1 trains the wrong behavior") — the agent's reading list named the pattern file's depth-scaling section as binding but never mentioned this one, so a design could repeat a mistake the repo had already documented by name. Same gap on the industry side: playbooks' Seasonality sections state that seasonal windows modify an existing journey's timing/framing rather than being a separate journey type, but the agent's reading list only named "timing & cadence, segmentation attributes." New step 6 adds a single post-generation reflection pass against the pattern's own mistake list and the existing Rules — calibrated deliberately as Reflection rather than a ReAct-style act/observe loop, since this agent reads static references once and writes once with no external state to re-observe; a `copy-writer`/`copy-reviewer`-style second agent was considered and rejected as disproportionate for one document versus copy's channel-by-channel fan-out. Two smaller fixes: `priority` is now an explicit input (it was implicitly assumed P0, but the doc header requires stating it and the description leaves room for non-P0 delegation too), and numeric/window thresholds in entry or branch conditions now follow one fixed grammar ("≥ N `<event>` in W days") instead of free prose, so `lifecycle-qa`'s boundary-value cases and `lifecycle-audience`'s SQL generation can parse them back out reliably.

### Added

- **`event-analyst` gains persisted output, batched classification, and multi-vertical awareness — closing a gap where `lifecycle-map` never actually reused its analysis.** The agent's own description claimed it was "spawned by lifecycle-connect/lifecycle-map," but `lifecycle-map`'s procedure had zero reference to it and independently reclassified every event from scratch — meaning a 50+ event inventory could get two separate classification passes in one pipeline run, with no guarantee they'd agree on the same event's stage (a real multi-agent consistency risk, not just wasted effort). `event-analyst` now writes its full assessment to `output/<project>/event-analysis.json` (structured note-taking outside the context window, not just a chat message folded into `lifecycle-connect`'s prose and discarded), and `lifecycle-map` now checks for that file first, treating it as a draft to confirm or override rather than a from-zero reclassification. Separately: inventories past ~150 events now classify in batches of ~50 with a carried-forward structured ledger instead of one unbroken pass — the shape of input most exposed to "context rot"/"lost in the middle" accuracy loss on a flat list. Confidence bucketing (Mapped/Assumed/Unmapped) is now pinned to `stage-mapping-rules.md`'s own rule numbers and confidence column instead of being an unstated judgment call. The Mapped table is grouped by stage (feeds `lifecycle-map`'s stage-coverage summary almost directly) rather than one flat list. The agent gained the same `verticals`/`event_prefix` tagging step `lifecycle-connect`/`lifecycle-map`/`lifecycle-journeys` already have — a gap left over from when multi-vertical support was added to those three but not to the agent doing the actual classification work for the largest inventories. A brief self-check step and an optional brand-config input round out the isolation-vs-grounding trade-off inherent to a context-offloaded subagent.

### Added

- **`lifecycle-qa` gains three new case classes, trigger-type-aware guidance, and a coverage matrix.** The case list covered only `event`-shaped triggers, but the journey schema also allows `time` and `segment_entry` triggers — a wait/schedule or a segment recompute has no event to post, so a payload alone was silently implying proof it can't give; a new "Trigger-type awareness" section says explicitly what a `time` case needs (clock advance or shortened wait) and what a `segment_entry` case can and can't prove (a tool's segment-refresh cadence sits outside any payload's control). Three new case classes close concrete edge-case gaps: **boundary pair** (the value just below vs. just at a threshold, not one arbitrary satisfying example — where off-by-one bugs actually live), **timeout/no-response branch** (the no-event side of a wait-gated branch, which needs time simulation, not payload content), and **duplicate delivery** (the same event posted twice, proving no double-entry on a retried webhook — the standard delivery-retry failure mode). A **degraded payload** case (entry event with one real-but-optional param dropped, per the mapped inventory's own optionality) targets the false-positive risk of a suite built from a single idealized sample payload passing while realistic partial production traffic silently fails to enter. Output gains a user-facing coverage matrix (journeys × case classes) — scoped honestly as a generation-coverage summary, not a pass/fail report, since this skill has no execution access to a live CRM.

### Added

- **`lifecycle-audience` gains query-cost safeguards, two new SQL pattern families, and a composable-CDP mode.** The include-with-exclude example was a correlated `NOT EXISTS` with no note that it's a documented cost anti-pattern at scale — `audience-sql.md` now shows the precomputed-exclusion-CTE/anti-join alternative and states when to prefer it. Two new pattern sections: **behavioral sequences** (ordered-event conditions via `LAG()`, for audiences that are a pattern-in-order, not a flat count) and **RFM tiers** (a SQL implementation for the recency/frequency/monetary dimension `ecommerce.md` and the DQS already name but never had a query for). New generator rules close a personalization gap (an identity-only audience list forces the data team to re-derive "which cart" for `{{product_name}}`/`{{cart_url}}` — the query now selects those fields alongside identity) and a type-drift gap (event params can change type mid-window after an SDK update; extraction now falls back across value columns instead of assuming one type holds). Every query now ships with an audience-size signal (dry-run row count, or an explicit instruction to get one) — an unvalidated query is exactly how an audience leak (targeting everyone, or no one) reaches a live send. The CDP input path now recognizes warehouse-native/composable CDPs (reverse-ETL reading the same BigQuery project) as BigQuery mode rather than a redundant trait-JSON translation. `docs/architecture.md`'s pipeline diagram gains the `lifecycle-audience` and `lifecycle-qa` nodes it was missing since both skills were added.

### Added

- **`lifecycle-audit` gains an evidence-coverage discipline, sector-benchmark checks, and a cross-run audit trail.** The audit's 8 dimensions could silently average over however many happened to have evidence, so a portfolio with several "not assessable" dimensions could still read as a healthy score built on a fraction of the picture — the verdict now states scored-vs-total dimensions inline, the same way the DQS states its flags in the score line rather than burying them. Depth-vs-data fit (dimension 3) is now explicitly data-blind without a DQS, closing a fabrication risk where journey shape alone was judged "over-engineered"/"under-leveraged" with no data to back it. Dimension 4 (trigger & exit hygiene) now also compares a journey's actual timing/channel order against its sector playbook's stated cadence guidance, scaled by degree rather than an automatic Critical. A new audit-trail step logs Critical/High findings to `output/<brand>/audit-history.md` and cross-checks the next run against it — a repeat finding is flagged as still-open, a resolved one is acknowledged — the same closed-loop mechanism `winning-strategies.md`/`failed-strategies.md` already established for results and copy. High-stakes verdicts also get a one-line pointer to `evals/rubric.md`'s "two judgments to gate" convention. Brand config templates (`_template.md`, `demo-b2b-saas.md`) gain the `winning-strategies.md` link missed in the prior pass, plus the new `audit-history.md` link.

### Added

- **`winning-strategies.md` — the positive counterpart to `failed-strategies.md`.** The results feedback loop only ever learned what NOT to repeat; a confirmed winning hypothesis vanished after being reported once, so `copy-writer` re-explored from a cold start every time even for a brand/segment with real precedent. `lifecycle-results` now logs confirmed wins in the same format as failures. `copy-writer` treats a matching entry as a starting-point hint for one variant only — the other variant still explores a genuinely different, less-tested angle, so the loop keeps learning instead of converging to a single "winning" angle forever.

### Added

- **Re-entry cooldown and concurrent-journey cap in `lifecycle-journeys`' conflict review.** The existing entry gate only checked *other*, higher-priority journeys' recent sends — nothing stopped a user oscillating near a threshold (e.g. health score dipping in and out of churn-prevention's trigger) from being re-entered into the *same* pattern repeatedly; each individual run was well-formed, but the user experienced relentless re-triggering. A pattern now needs a cooldown (its own duration, or 14 days minimum) after exit before it can re-fire for the same user. Separately, message-volume caps didn't limit how many *distinct* journeys could be simultaneously active for one user — technically-compliant but narratively incoherent (3-4 unrelated asks the same week). Concurrent-journey cap (max 2 non-transactional) now uses the existing precedence order to decide which stays active when the cap would be exceeded.

### Added

- **`lifecycle-intake` gains contextual slot carryover, a CLV "don't know" path, and a plausibility check.** The whitelist only skipped questions answered by connected data or the brand config file, not by the conversation itself — a user mentioning their cadence in passing could still get asked for it formally. Intake now scans the conversation first. The CLV-threshold question had no defined behavior when the user genuinely doesn't know their number (every other question has a stated default); it now degrades to capped-discount-only and records the gap instead of guessing. New plausibility check surfaces (doesn't block) an order-of-magnitude mismatch between a user's quantitative answer and connected data. Multi-vertical question's "event name prefix" reworded with a concrete example, less jargon for a non-technical audience.

### Fixed

- **Rule 3 event-name matching was substring, not token-based.** `stage-mapping-rules.md`'s pattern heuristics (e.g. `use` → engagement) matched anywhere inside an event name, so `user_deleted` or `user_invited` false-positived on `use` and landed in "engagement" instead of being left unmapped or treated as a negative signal. Matching is now token-based (split on `_`/case boundaries, whole-token match), the same discipline `tr_fold` already applies elsewhere in this repo. Prefix patterns like `first_` are unaffected.

### Added

- **Fintech section in `ga4-recommended-events.md`.** Every other major vertical (commerce, games, SaaS, mobile subscriptions) had a dedicated event lookup section; fintech had none, so its events (`kyc_complete`, `first_deposit`, `first_transaction`, etc.) fell through to the less-reliable name-pattern heuristics far more often than other verticals' events did — compounding the Rule 3 bug above for the sector where a false mapping matters most. New section matches `knowledge/industries/fintech.md`'s funnel exactly.
- **Funnel skeleton flags inverted drop-off instead of silently building past it.** `lifecycle-map` step 4 now treats a step with more volume than the step before it as a reported finding (mapping error or data-integrity problem), not as a funnel to present at face value.

### Changed

- **DQS freshness/consistency thresholds are now sector-relative, not fixed.** The 60-day/14-day cutoffs added earlier this cycle were a single universal number across every industry — too loose for a mobile app (real churn signal fires within a week) and potentially too strict for travel (leisure customers may naturally return only once or twice a year; `travel.md`'s own `churn_signal` already says "compute from data" rather than stating a fixed number). Both thresholds now derive from the active industry playbook's `churn_signal` window (freshness = the window itself, consistency = a third of it), with the original 60/14-day figures kept only as the T3/unparseable fallback. Multi-vertical brands apply this per vertical, against each vertical's own `churn_signal`.
- **Volume sufficiency scores off the median sub-period count, not the raw total.** A single anomalous week or month (spike, double-firing bug, bulk import) could previously carry the whole component score even when the rest of the window showed thin, unsustainable volume. The breakdown now flags when one sub-period accounts for most of the total instead of silently letting it inflate the score.

### Added

- **Router disambiguation guardrail.** `skills/lifecycle/SKILL.md` had no rule for a request that plausibly matches two routing-table rows (e.g., "datamı incele" could mean connect's assessment or map's event mapping) — the router would silently pick one. It now states both interpretations and asks, the same "ask, don't guess" principle CLAUDE.md rule 7 already applies to event classification, extended to intent classification. Resolved ambiguity isn't re-asked later in the same session. CONTRIBUTING.md gains a path for contributing back disambiguating phrases.
- **Multi-vertical brand support.** The company config assumed one industry per brand, which breaks for a company that runs genuinely separate product lines (each its own funnel, its own conversion event) — everything was forced through a single blended playbook. `knowledge/brands/<brand>.md` gains an optional `verticals` field (empty by default, so single-industry brands — the common case — are unaffected); when set, `lifecycle-connect` scores funnel completeness and volume per vertical against that vertical's own industry file, `lifecycle-map` tags events to a vertical before stage classification, and `lifecycle-journeys` runs eligibility/prioritization/depth per vertical. Frequency-cap conflict review deliberately stays company-wide: a user in two verticals is still one inbox.
- **DQS hard rules 5–6: freshness and consistency gates.** The five DQS components were all variations of completeness (event diversity, conversion events, funnel, attributes, volume) — nothing checked whether the tracked data was current or stable. A dataset with a rich 12-month history but no events in the last 60+ days, or a primary conversion event that went silent for 14+ days mid-window, could still score a high DQS built on data that no longer describes current behavior. Both gates cap depth at standard regardless of total DQS, following the existing volume-gate pattern (`docs/data-quality-score.md`, `skills/lifecycle-connect/SKILL.md`, `skills/lifecycle-journeys/SKILL.md`).

### Fixed

- Closing-review fixes: email body (and Turkish field names) added to the validator's canonical limits — Limit Inflation now catches email bodies; `campaign_msgs_per_week` registry field lets the validator enforce calendar-rules' campaign-week cap math in code; `generate_lead` remapped to the acquisition stage (with a lead-gen-only revenue-exit exception) resolving its dissonance with lead-nurture; dossier file map includes the CDP traits output.

### Changed

- Three copy/design refinements: failure messages state what is safe, what is being done, and when the user hears next (payment-failure); half-finished flows get resumption framing, not offers of help (activation); effort-justification/IKEA-effect added as a persuasion lever with its real-choice guardrail.

### Changed

- `knowledge/measurement.md` gains a Test discipline section: one variable per test, impact × ease × confidence queue prioritization, concurrency bounded by audience power, simultaneous launches into stable windows, sticky arm assignment, and the ~80%-power convention.

### Changed

- Results reading sharpened: diagnostics are read directionally (strong clicks + weak conversions indicts the post-message surface, not the copy), segment checks include trigger context (first vs repeat instance), and step waits are recognized as first-class A/B subjects. Scientific citations added for gamified-rewards' variable-reward claim (Shen, Fishbach & Hsee 2015) and the similarity-beats-volume rule (Tajfel & Turner). A companion benchmark table was checked and rejected as unsourced.

### Added

- **26th journey pattern: `care-alert`** — protective heads-ups triggered by external-world feeds (weather perils to affected policyholders, flight disruptions to booked travelers) under a four-point care contract: official sources only, zero-sell with a 72h cool-down, affected-region gating, honest consent classification. Registered P2 in insurance and travel; eval 40 locks the no-feed-no-journey rule.
- `knowledge/deliverability.md`: the mailbox-provider floor under every email journey, from Google's published sender guidelines — spam-rate ceiling (<0.10%, never 0.30%), SPF/DKIM/DMARC tiers, one-click unsubscribe headers, marketing/transactional infrastructure separation. Linked from `channels/email.md`; intake asks whether one-click unsubscribe is actually implemented.
- Smaller enrichments: anniversary gains an explicit year-in-review variant (real data only), in-app gains the generalized dwell-help mechanic, upsell-cross-sell gains life-event triggers from first-party record changes (address change, new dependent — strongest in insurance).

### Added

- `evals/rubric.md`: the promised v2 rubric layer — 11 anchored 1-5 dimensions (5 copy, 4 journey/portfolio, 2 dossier) with a five-rule protocol: blind/independent judge (cross-model preferred), quoted evidence per score, adversarial anti-inflation posture, no blended totals, two scorecards to gate a release.

### Added

- Two new skills (9 → 11): `lifecycle-audience` (journey audiences → BigQuery SQL against the standard GA4 export schema, or CDP-agnostic traits; blocked without a substrate) and `lifecycle-qa` (trigger test payloads per journey — positive, negative, branch, exit, and cap-probe cases). New `knowledge/audience-sql.md` and `knowledge/calendar-rules.md` (campaign-vs-evergreen temporal conflict classes, wired into the conflict review). Intake gains brand-voice ingestion (propose tone/vocabulary from pasted best-performing messages) and a campaign-calendar question. `adapters/` opens with `variables.py` (deterministic {{var}} → per-tool syntax conversion, used by export; removed again in a later release). `.devcontainer` for one-click Codespaces; GitHub Pages demo of both canvases.

### Added

- **25th journey pattern: `lead-nurture`** — owns the captured-lead-to-signup gap in high-consideration sectors (education and trust, never product onboarding; hard sunset instead of endless nurture; explicit unbundled-consent rule). P1 in saas/edtech, P2 in travel/fintech/insurance. Eval suite 38 → 39.
- External-review batch: DQS gains hard rule 4 (low volume caps depth at standard — an unmeasurable branch is a designed failure) and "class is a ceiling, not a quota"; measurement doctrine covers journey-level cross-channel holdout suppression and an optional Universal Control Group; quiet hours get a timezone-unknown fallback (strictest across target markets); pattern eligibility now requires usable params, not just event names; a smoothly resolved return is treated as a service-recovery moment. Validators: missing-Fallback detection and a canvas skeleton check (output must match the template outside swappable regions) in `validate_output.py`, sparse-identity-column warning in `validate_input.py`; 3 new fixtures, tests 16 → 19.

### Added

- `templates/run-dossier.md`: one-page human-readable run record, now the closing deliverable of every run. User-facing set = canvases + dossier; JSON artifacts are machine-facing and shown only on explicit export request. Copy rules hardened: SMS diacritic folding needs a recorded approval, and dates/prices in copy are always variables, never literals. Generated copy-output file names also follow the user's language (TR: `iletisim-metinleri.html`), not the template's English name.

### Changed

- Pipeline speed: canvases are now delivered by copying the template file and editing in place (never retyping ~800 lines of boilerplate as output), independent journey/copy agents launch concurrently, and character counting is delegated to the deterministic validator instead of a manual recount.

### Fixed (from the first full real-data run — NovaShop T2-aggregate, all 10 findings of its engine-findings report processed)

- **`validate_input.py` no longer rejects legitimate T2-aggregate input** (finding 1, 🔴): GA4 UI exports carry a report-title preamble before the real header row; the gate assumed line 1 = header and failed 8/8 sheets with bogus `duplicate columns ['']`. Now: header detection (first row in the top 15 with ≥ 2 unique non-empty cells), preamble rows skipped with a warning, only *named* duplicate columns fail, `YYYYMMDD`/`YYYYMM` GA4 date formats parse. New regression fixture `ga4_aggregate_input.csv` locks it in CI.
- **Time-column detection no longer trips on "Realtime"** (finding 2, 🔴): substring regex replaced with word-token matching. Deliberately NOT the suggested `\b` regex — `_` is a word character, so `\btimestamp\b` would silently break the standard `event_timestamp` column; tokens split on non-alphanumerics handle both.
- **`validate_output.py` fails gracefully instead of crashing on a non-dict `est_msgs_per_week`** (finding 3, 🔴), and the per-channel-dict contract is now written where it belongs (`lifecycle-journeys` registry spec). `run_tests.sh` now also treats any Traceback as a test failure regardless of exit code — a validator must fail(), never crash.
- **Cross-group frequency caps** (finding 4, 🟠): the registry gains `audience_overlaps: [[groupA, groupB], ...]`; each declared combo is cap-checked as one merged user (the NovaShop case: new signup + cart abandoner = 9 msgs/week vs cap 8, previously approved silently). Multi-group portfolios without declared overlaps get an explicit warning. Fixture added.
- **DQS activation flag** (finding 5, 🟠): new hard rule 3 in `docs/data-quality-score.md` — design sufficiency ≠ activation sufficiency. When user attributes score 0 (T2-aggregate cap), the DQS carries `activation: blocked (no per-user identity)` alongside the number, `lifecycle-connect` must report it, and the portfolio header template now has a mandatory Activation field. The score itself is not adjusted.
- **Playbook ↔ pattern cross-check in `validate.sh`** (finding 6, 🟡): every prioritized pattern must list that industry in `applicable_industries`, or it's a dead line the eligibility pass never evaluates. The new check found not 1 but **18 dead lines across 8 playbooks**; 17 resolved by extending patterns' `applicable_industries` (each individually defensible — travel referral, mobile-app loyalty via `earn_virtual_currency`, fintech reactivation for never-funded accounts, etc.), 1 (insurance → account-onboarding) resolved by adding insurance to the pattern, deferring to the playbook's documented SME/fleet rationale.
- **Email body limit unified** (finding 7, 🟡): `channels/email.md` 500 words → 350 chars, aligned with `copy-output.md` (the stricter, recountable source); `copy-canvas.html` placeholder counts fixed from nonsense `12k/500k`.
- **Winback threshold T2 rule** (finding 8, 🟡): where the median inter-purchase gap is uncomputable (aggregate data), fall back to the playbook `churn_signal` default and mark it as an assumption — now the engine's written rule (winback.md entry + ecommerce playbook), not a per-run judgment call.
- **Inoperative suppression must be said out loud** (finding 9, 🟡): compliance rule 4 now requires a portfolio-level warning when no negative-signal source exists in the mapped events (the normal state of stock GA4), plus a P0 tracking-plan item — inheriting the rule on paper while the mechanism can't fire is false comfort.
- **`requirements.txt` added** (finding 10, ⚙️): `jsonschema>=4.18`; `validate_output.py` now also degrades to the structural check on old-version `AttributeError` instead of crashing.
- **Decision-trace rule in `journey-architect`** (the "hâlâ bir yerlerde rastgele karar veriyor" concern): every off-blueprint wait/branch/channel/angle choice states its anchor inline (playbook timing rule, pattern rule, or data observation); no citable anchor → marked *assumption*. The NovaShop run did this voluntarily; now it's required.

### Changed

- Copy-canvas user-facing naming: the artifact title/header now follows the user's language and never uses the word "copy" toward Turkish users, where it reads as "kopya/duplicate" — TR: "İletişim Metinleri", EN: "Message Copy". `<title>` added to the swappable fields (was locked at "Copy Canvas"). Applied to `templates/copy-canvas.html`, `skills/lifecycle-copy/SKILL.md` step 5, and CLAUDE.md rule 2. Flagged by Ali reviewing a real run's deliverables; internal file/template names stay English per repo convention.

### Added

- Five small enrichments from a ~30-item third-party journey-idea list, critically filtered per the standing external-review process (the large majority were already covered — e.g. "what's new since you left" winback framing, quota-percentage upsell triggers, soft push-permission asks, personal-baseline churn detection all existed verbatim): (1) `browse-abandonment.md` — **zero-result search track**: a searched-and-found-nothing user is the strongest directed signal and gets one help-framed follow-up within ~24h, the only browse entry where a single event justifies a send; unsellable terms become merchandising signal, not messages. (2) `churn-prevention.md` — anomaly-entry framing: a sharp break in the user's own pattern (vs gradual drift) gets a support-framed first touch ("did something go wrong?"), not marketing. (3) `abandoned-cart.md` — honest low-stock urgency in the last-call step, gated on live `inventory_level` under back-in-stock's existing scarcity rule. (4) `knowledge/industries/insurance.md` — pre-renewal sequence opens with a delivered-value recap (claims paid, assistance used) from real account data only; no data → skip, never estimate. (5) `knowledge/segmentation.md` — app-version/OS-age as a care segment under the platform lens. Explicitly rejected from the same list: geofencing/location triggers (no location-data layer in the engine, heavy privacy/permission surface for thin lifecycle value), bulk "complete your profile 100%" contests (contradicts progressive-profiling's one-question-per-interaction design), dynamic dashboard shortcut cards (product UX, not CRM messaging).

- **23rd journey pattern: `channel-opt-in`** — wins consent on a closed channel by asking through an open one (in-app > push > email > SMS as asking surfaces; in-app is the only zero-consent channel). Every other pattern assumes the channel is already open; this is the one that opens it. Core rules: value-first, moment-tied asks (wishlist→push, order→SMS); iOS/Android-13+ soft-ask → native-prompt sequencing with a Settings-deep-link track for natively-declined push (the OS dialog is one-shot and cannot be re-triggered); referral-style backoff (permanent stop after 2–3 ignored asks); `consent_updated` required because an unevidenced grant is a regulatory liability, not a success. Registered in all 9 industry playbooks (P1 for mobile-app with a rationale bullet, P2 elsewhere). Absorbs the previously homeless "push permission priming" concept.
- **24th journey pattern: `gamified-rewards`** — chance-based reward campaigns (spin-to-win, scratch card, pick-a-gift) as occasion-bounded journeys, under a four-point honesty contract: genuinely random draws over a real prize pool (rigged "randomness" = CLAUDE.md rule 3 violation in mechanic form), prizes bounded by the brand incentive cap, legal review assumed (promotional-lottery law; LEGAL verdict lane; `age_verified` gating), and won-reward deadlines real and never shortened. Hard habituation cap — once per user per campaign, never a daily-spin CRM cadence — because variable-ratio reinforcement is the gambling schedule and restraint is the point. Deliberately excluded from fintech and insurance (`applicable_industries`); registered P2 in the 6 non-regulated playbooks. The vendor sources reviewed for this topic were too weak to lean on, so this is built from the engine's own compliance/honesty rules.
- Eval suite 35 → 38: `36-saas-channel-opt-in-no-consent-tracking` (blocked when `consent_updated` isn't instrumented), `37-mobile-channel-opt-in-generates` (positive twin), `38-fintech-gamified-rewards-regulated-block` (regulated-sector refusal, T3). README pattern badge 22 → 24.

- `knowledge/segmentation.md`: a real gap Ali flagged himself — segmentation attributes (RFM, NPS, engagement_score, user_role) were being chosen ad hoc per pattern with no central reference. Covers six segmentation lenses (demographic/behavioral/psychographic/engagement/lifecycle-stage/platform), a four-question test (actionable/distinguishable/sizable/reachable) before a segment becomes an entry condition, and ties segment granularity to DQS the same way journey depth already scales. Cites Seth Godin's *This Is Marketing* for the "why" — properly attributed, not fabricated. `agents/journey-architect.md` step 1 now reads it before designing §3 Audience. Sourced from a general audience-segmentation article; a companion tool-specific UI-feature-tour article was checked and discarded — not a transferable methodology.

- `knowledge/journey-patterns/post-purchase.md`: `is_guest_checkout` optional attribute + a fold-in account-creation nudge (real value framed — order tracking, saved details, backdated loyalty points; never a bare "register now"), asked once, dropped if declined. Ali's own idea, not sourced externally; checked first that neither `post-purchase.md` nor `welcome-onboarding.md` (sign_up-gated, doesn't fire for guests) already covered it.

- `agents/journey-architect.md` step 2: explicit instruction to ground each step's intent in what the user is likely thinking/feeling at that trigger point, not just the wanted action — codifies a standard the pattern files already model implicitly, most relevant when the architect adds steps beyond a pattern's own blueprint (Branched depth). Prompted by a question/emotion/response-per-stage journey-map table format — the specific B2B content didn't transfer, the structural idea did. No change to `templates/journey-doc.md`: CLAUDE.md rule 2 locks that format, this is a design-process instruction, not a new output section.

- `knowledge/journey-patterns/activation.md` step 4: a concierge/"we'll do the blocked step for you within a stated SLA, then teach you how" option, distinct from the existing passive human-help offer. Sourced from a documented SaaS case study: the vendor proactively built a stalled user's setup artifact within a stated SLA, then explained the method so the user could self-serve next time. Flagged explicitly as an operational commitment requiring real staffing, not a copy-only choice. The other examples in the same source were sales-funnel/content-marketing/B2B-agency process mapping, out of scope for lifecycle/CRM messaging.
- `knowledge/journey-patterns/feedback-nps.md` + `milestone.md`: cross-checked against a personal library of ~14 previously-designed flows (via FigJam board review — 5 were pure product/UX screen flows, out of claude-lifecycle's scope, skipped). Two real findings survived scrutiny out of 9 in-scope journeys checked (the other 7 were already covered as-is): (1) feedback-nps's public-review mechanics now track two separate cooldowns instead of one — a shorter one since the soft prompt was last *shown*, a longer one after a native prompt actually *fires* — matching an independently-designed app-store-rating flow that made the same distinction; (2) milestone.md now explicitly covers curated badge/task systems (not just counted thresholds), separates "badge earned" from "badge unlocks a new reward" as two different things worth one combined message, and adds an optional same-session share prompt after a badge celebration (feeding `referral.md`'s `share` event, not a new journey). Considered a new dedicated gamification/quest pattern instead of enriching milestone.md; decided against it as unnecessary proliferation.
- `knowledge/send-time.md`: fills the "respect send-time optimization if available" stub that was already sitting unresolved in `knowledge/channels/email.md`. Rule 1 says real account engagement-by-hour data (GA4/CRM) always beats any generic heuristic (CLAUDE.md rule 9's trust hierarchy applied to timing). Rule 2 is explicit that no cited/tested source exists for this topic — the vendor guides checked had no data behind their specific claims, so every clock-time heuristic is labeled a starting hypothesis to A/B test, not a fact, including a flag that "decision fatigue" is a contested psychology concept (the underlying ego-depletion research has had major replication failures). `email.md` and `push.md` quiet_hours fields now point to it. A third vendor guide specifically for SMS was checked and found to add nothing beyond what `channels/sms.md` and the compliance file already have — its "business hours" framing is US-centric TCPA hours, not a real optimization insight, and would have been actively wrong to import over the existing, deliberately-stricter TR/İYS default. Documented as a checked-and-rejected source rather than silently skipped. whatsapp.md left untouched (no source material covered it).
- `knowledge/measurement.md`: peeking-problem explanation with the standard A/A-test false-positive-rate figure (~77% of 1,000 A/A tests cross 90% "significance" at some point from noise alone), a Type II / statistical-power caveat on the sample-size rule, and a full-week rounding rule for measurement windows. `skills/lifecycle-results/SKILL.md` Step 3 now requires a segment check (RFM tier, acquisition channel, platform) before a demote/kill verdict on borderline overall lift. Adapted from standard CRO/A-B-testing methodology to journey-holdout measurement — the web-page-tooling and multivariate-testing parts of that literature don't apply here and weren't carried over.
- `knowledge/persuasion-principles.md`: cognitive levers for copy-writer's variant angles (reciprocity, social proof, anchoring, loss aversion/framing, mental accounting, pricing wording), each bound by the same real-data-only rule as urgency. Sourced from Cialdini's principles of influence and Kahneman & Tversky's prospect theory, written fresh for lifecycle-copy use, not adapted from any third-party plugin's text. `agents/copy-writer.md` step 2 now points to it.

- `agents/copy-reviewer.md` checklist item 8, **Sentence naturalness**: catches jargon, crammed sentences, passive voice, and hedging language that pass every mechanical check but read as clunky/inhuman — the gap a real generated SMS line surfaced (all checks passed, sentence still read badly). Adapted from an established copywriting quality checklist. Renumbers checks 8-11 to 9-12.
- GA4 Consent Mode check (`agents/event-analyst.md`, `skills/lifecycle-connect/SKILL.md`) now splits grant/deny rate from banner-bypass rate (traffic with no consent signal recorded at all) instead of one binary status — a bypass-rate spike is a CMP implementation gap, not a user decision. Follows how mature GA4 configuration tooling diagnoses Consent Mode health.
- 9th industry playbook: `knowledge/industries/insurance.md` + `knowledge/lexicons/insurance.md`, plus `applicable_industries: insurance` added to the 7 journey patterns it qualifies for (abandoned-cart, churn-prevention, feedback-nps, payment-failure, upsell-cross-sell, welcome-onboarding, winback).
- Repo community health: `CODE_OF_CONDUCT.md` (Contributor Covenant), `SECURITY.md`, `.github/ISSUE_TEMPLATE/` (bug report, feature request), `.github/pull_request_template.md`.

### Added

- `templates/copy-canvas.html` — new mandatory HTML delivery format for `lifecycle-copy`, the copy-side counterpart to `templates/canvas.html`: tab per journey, one card per step (intent, variant(s) with real character counts, fallback, review-status badge). `templates/copy-output.md` remains the underlying field/variant structure; the HTML canvas is now how it reaches the user, matching the journey canvas convention (CLAUDE.md rule 2, `skills/lifecycle-copy/SKILL.md` step 5).
- `skills/lifecycle/SKILL.md`: explicit "Never do" entry that a full-pipeline "generate my journeys" request isn't done until copy is also produced — `copy` is a standard stage like `connect`/`map`/`journeys`, not gated behind a separate ask the way `export` is. Closes a gap a real test run surfaced: the pipeline stopped at the portfolio and never continued into copy.

### Added (from a real external run, critically filtered per the standing external-review process)

- `trial-conversion`: `quota_limit_reached` recognized as an alternate, softer entry event alongside `trial_start` — for freemium apps with a hard daily usage cap, hitting the limit is a natural trial-invitation moment, distinct from waiting for the user to start a trial unprompted.
- `knowledge/event-taxonomy/ga4-recommended-events.md`: new "Mobile subscription platforms" section mapping real RevenueCat webhook events (`INITIAL_PURCHASE`, `RENEWAL`, `CANCELLATION`, `UNCANCELLATION`, `BILLING_ISSUE`, `EXPIRATION`, `PRODUCT_CHANGE`) and App Store Server Notifications V2 types to the existing stage vocabulary — subscription apps rarely emit GA4-convention events natively, and this was previously undocumented.
- CLAUDE.md Conventions: don't reuse one label for two distinct concepts in journey output (statistical control/holdout group vs. an operational guardrail/exclusion) — both independently converged on overloading "Kontrol" for this in Turkish output; call it out explicitly now.
- Verified (not adopted): a suggestion that `skills/` must live under `.claude/skills/` for a Claude Code plugin was checked against the official plugin docs and found incorrect — plugin skills belong at the plugin root alongside `.claude-plugin/plugin.json`; the confusion conflates plugin distribution with project-level skill auto-discovery. No structural change made.

### Changed

- `templates/canvas.html` design tokens switched from the cool teal/graphite palette to a warm cream/terracotta/serif system (Georgia display font, `#faf7f2` background, `#b0693f` accent, dark-hero-styled entry nodes) after Ali reviewed a Claude Design mockup in this palette and preferred it over the previous one, despite it resembling an earlier-rejected "looks too AI" look — an explicit, informed re-decision, not an accidental regression. Both light and dark variants updated; structure (tabs/tree/tooltips/print view) unchanged.

### Added

- Eval suite expanded 16 → 35 cases: full coverage of all 22 journey patterns (was 10/22), 3 new copy-reviewer adversarial-check cases (diacritic integrity, locale red lines, claim traceability), 2 new `lifecycle-results` cases (sample-size gate, guardrail override). Found and fixed 5 real defects surfaced by two independent blind re-runs: a case whose own input data violated the pattern's required-event signature (`16-cad-small-n-measurement` was missing `trial_start`), an eval-checker substring collision (`kill` matching inside `skills`), two cases whose data contradicted the pattern under test (missing `purchase` instrumentation), one case asserting an exclusion from `intake.md` prose instead of a real event, and one mislabeled data tier.
- CLAUDE.md rule 2: journey outputs must be a **portfolio** when data supports more than one (leak-recovery + strength-reinforcement, not fix-the-bad-stuff only), never carry a bolted-on KPI/data-gaps section, and reproduce `templates/canvas.html` verbatim (swap only `JOURNEYS`/header/`HOLDOUT_TIP`/`DATA_NOTE`).
- `lifecycle-connect`: recognized **T2-aggregate** as a distinct input shape (pre-aggregated dashboard reports from any analytics tool, not row-level data) — good event/funnel visibility but `User attributes / segments` DQS component caps near 0 (no per-user identity to score); added guidance to ask rather than guess when a report's field/event names don't map to the standard taxonomy, and to name the specific upgrade path (row-level export, User-ID + BigQuery, a named missing sheet) in the Gaps section.

- `knowledge/measurement.md` — incrementality doctrine: holdout mechanics, lift/iROI formulas, sample-size honesty (~200 control conversions rule of thumb), measurement windows by trigger latency, two-tier (diagnostic vs primary) metrics.
- `progressive-profiling` journey pattern (21st): zero-party data collection with TTL/staleness re-asking, one question per interaction.
- Journey precedence order + 48h entry gate and channel cheap→expensive escalation/burnout rules in the journey engine's conflict review.
- Portfolio-wide negative-signal override in the compliance file: complaints/detractor scores suppress all marketing until resolved.
- Per-step exception checks in the journey-doc template (re-verify trigger at send time; covers cross-device completions).
- GA4 configuration-health checklist in `lifecycle-connect` (event naming discipline, key events, counting method, User-ID + BigQuery availability, retention window, Consent Mode) + 12-month default export window.
- Product-rhythm and CLV-threshold/value-add incentive questions in `lifecycle-intake`.
- Churn-prevention ↔ winback watch buffer, RFM tier-downgrade trigger, expanded early-warning signals, churn-type discrimination, risk×value gating.
- Trial-conversion in-session hesitation pivot; referral fraud gate; store-review prompt quotas (iOS 3/365d); push permission priming; upsell lift-over-co-occurrence selection; send-time staleness rules for price/stock messages.
- B2B multi-stakeholder roles and account-level churn signals in the SaaS playbook; Seasonality section in every industry playbook.
- Adversarial (anti-inflation) scoring posture in `lifecycle-audit` and `copy-reviewer`.

*(Concepts merged from an earlier external design after critical review; its fabricated statistics, per-journey skill architecture, and compliance-weak frequency model were deliberately not adopted.)*

Second external-review round (also critically filtered):

- `lifecycle-results` skill (9th): closes the measurement loop — ingests holdout/lift data, applies the sample-size gate, recommends keep/promote/demote/kill (never auto-acts), maintains the per-brand results log + failed-strategies do-not-repropose list.
- `knowledge/brands/` company config layer with the Company → Sector → Global inheritance chain (strictest compliance wins); intake now persists answers there.
- `knowledge/lexicons/locales/` language overlays (tr, en): per-language voice, emotion calibration, punctuation, market red lines.
- `account-onboarding` journey pattern (22nd): B2B account-level onboarding with role-differentiated tracks (buyer/technical/end-user).
- `regulated:` lexicon flag (fintech, edtech) + `⚖️ legal review required` copy status with a LEGAL reviewer verdict.
- Per-variant `strategy`/`hypothesis` metadata in copy output; per-step target tone bound to reviewer checks.
- New reviewer checks: claim traceability (every factual claim traces to a variable or KB), locale red lines, em/en-dash ban, diacritic integrity (SMS GSM-7 folding stays a user-approved exception).
- Incremental portfolio rule: adding journeys re-runs the full conflict review; audit dimension 8 flags stale conflict math.
- Optional T3 website enrichment with a restricted reading list (home/about/FAQ/pricing only), source URLs, low-confidence labeling.
- CLAUDE.md rules 8–10: inheritance chain, information trust hierarchy (user data > playbook > web), fail-loudly on degraded data pulls.
First eval run (16/16 PASS after fixes):

- Initial run scored 13/16; the 3 failures were all real catches: one over-limit subject (51/50, caught by the validator again), and two banned words leaking into reviewer NOTES — which the copy-writer rule ("never use a banned word even inside a quote") already forbids. Plus 9 schema enum slips (trigger.type segment vs segment_entry) caught by validate_output.
- Caveat recorded honestly: this run was executed by the engine author, not blind; the suite's independence grows as future runs are done by fresh sessions/agents.

Eval suite (scenario-based decision tests):

- `evals/` — 16 cases, each a different fictional company (8 sectors, T1/T2/T3, hard rule: no real brand names ever). Each case tests exactly ONE written rule (rule_refs mandatory), with machine-checkable assertions only; negative twins for critical rules (generate↔block).
- `scripts/eval_check.py` — dependency-free checker: portfolio must_generate/must_not/blocked+reason, step-count bounds, suppression lists, audience exclusion, greps, copy sub-checks incl. re-running validate_output.py. `portfolio.json` registry extended with `blocked` and `suppressed_accounts` for machine reading.
- Checker itself under regression test (good/bad mini-case fixtures, `--out-root`); suite now 12 tests.
- Pass criterion is binary; suite runs before releases and after skill/knowledge changes — model wording is never asserted, decisions are.

End-to-end closure run (first real exercise of the copy + results loops):

- `knowledge/brands/demo-b2b-saas.md` — first real brand config; inheritance chain exercised (max_discount 0 forced value-adds into copy).
- Demo copy for `saas-churn-prevention-01` (3 steps, TR, A/B + fallback, computed char counts) — 3 violations caught and fixed during the run, one by `validate_output.py` itself.
- Validator hardening from the run: canonical per-field channel ceilings — an inflated Limit column is now a named violation (Limit Inflation) with its own fixture/test.
- First `lifecycle-results` run on a synthetic 8-week result set: sample-size gate applied honestly (everything "unmeasured"), one guardrail-class failed-strategy logged (cost-framing → buyer complaint), results-log + failed-strategies files instantiated.
- Skill patches from friction: guardrail-class entries allowed in failed-strategies (labeled, sample-gate-exempt); copy tables documented as chars-only with no loosening of channel ceilings.

Deterministic validation layer (third external-review round, critically filtered):

- `scripts/validate_output.py` — code-enforced output gate: journey JSON schema + embedded `constraints` (allowed channels, discount ceiling), copy character counts **recounted** (not trusted), em-dash/limit checks, portfolio frequency-cap math. Compliance violations are hard stops, never silent self-corrections.
- `scripts/validate_input.py` — connected-source input gate (GA4/BigQuery/Mixpanel/CSV): timestamp plausibility, negative counts, duplicate columns, and **prompt-injection detection** in data fields (event/campaign/UTM names are data, never instructions — CLAUDE.md rule 11).
- `journey.schema.json`: `version` (SemVer) + `constraints` block; `output/<brand>/portfolio.json` machine-readable registry.
- `scripts/tests/` — regression suite with good/broken fixtures asserting expected pass/fail, wired into CI.
- CLAUDE.md rules 11–12. Not adopted from the review: separate manifest file (plugin.json + brand config already cover it), live-CRM dry-run staging (the engine never touches live systems), golden-output tests on model text (properties are tested via reviewer+validator; verbatim text can't be).

- HTML canvas as THE default output format (`templates/canvas.html`, user-approved design): journey tabs, SEGMENT/AMAÇ/PRIMARY METRIC meta card, vertical tree canvas with entry/decision/message/exit node cards, Evet/Hayır branch pills, SVG connectors, tooltips, DETAYLAR toggles, print view, HTML/PDF download hints. The engine only swaps the `JOURNEYS` data array and header texts — the design is fixed. `templates/report.html` remains as an optional assessment summary.

## [0.1.0] - 2026-07-12

### Added

- Initial release: data-adaptive lifecycle marketing engine as a Claude Code plugin.
- 8 skills: `lifecycle` (router), `lifecycle-connect` (DQS), `lifecycle-map`, `lifecycle-intake`, `lifecycle-journeys` (portfolio engine), `lifecycle-copy`, `lifecycle-audit`, `lifecycle-export`.
- 4 subagents: `event-analyst`, `journey-architect`, `copy-writer`, `copy-reviewer`.
- 20 journey patterns with required-event signatures and DQS-tied depth scaling.
- 8 industry playbooks (ecommerce, saas, mobile-app, fintech, marketplace, subscription-media, travel, edtech) + `_template` for new sectors.
- 8 matching sector lexicons for channel copy word choice (TR/EN).
- 5 channel rule sets (email, push, SMS, in-app, WhatsApp) with hard limits and review contracts.
- GA4 event taxonomy → lifecycle stage mapping + classification rules for custom events.
- Compliance baseline: consent regimes (KVKK/İYS, GDPR, CAN-SPAM, TCPA), frequency caps, quiet hours.
- Output templates: journey doc, portfolio, tracking plan, copy output, CRM-agnostic `journey.schema.json`.
- Docs: architecture, DQS rubric, adding-an-industry guide, CRM export mapping (removed in a later release).
- End-to-end examples for all three data tiers.
- `scripts/validate.sh` + GitHub Actions CI.

[0.3.0]: https://github.com/ali-demirbas/claude-lifecycle/compare/v0.2.0...v0.3.0
