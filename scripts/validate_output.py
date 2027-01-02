#!/usr/bin/env python3
"""Output validator for Lifecycle Journey Builder deliverables.

Checks generated artifacts against machine-enforceable business rules BEFORE
they reach the user. Compliance-class violations are hard failures (exit 1):
the engine must stop and report, never silently self-correct.

Usage:
  validate_output.py journey <file.json> [...] [--timeline] [--quiet]
                                                      journey JSON: schema + business rules;
                                                      --timeline adds one line per path; --quiet hides ok lines
  validate_output.py copy <copy.md> [...] [--max-discount N] [--sector SLUG]
                                                      copy doc: recount chars, limits, em-dash,
                                                      discount ceiling, candidate banned/spam terms
                                                      (--sector enables the lexicon/spam-word check)
  validate_output.py portfolio <portfolio.json>       registry: unique ids + frequency-cap math
  validate_output.py consistency <journey.md> <journey.json>
                                                      cross-check id/depth_class/step-channels/
                                                      branch-presence/KPI-count+types agree
                                                      (never diffs intent text or wait-duration
                                                      equivalence — those stay a human read)
  validate_output.py copy-canvas <copy.md> <copy.canvas.json>  canvas object carries exactly the reviewed texts
  validate_output.py timeline <journey.json>           per-path send times + worst 7-day load
  validate_output.py dossier <dossier.md>             DQS line carries a reliability tag
  validate_output.py audience <audiences.sql|audiences-traits.json>
                                                      every audience: activation_status + validates
  validate_output.py all <output-dir> [--max-discount N]
                                                      also auto-pairs a journey-doc.md with its
                                                      journey JSON (by id) for the consistency check

Exit codes: 0 = pass (warnings allowed), 1 = violations found, 2 = usage error,
            3 = no violations but critical items unverifiable (never report as passed).
"""
import glob
import json
import os
import re
import sys

from _validate_common import (fail, failures, tr_diacritic_stripped_hits, tr_fold, unverifiable,
                              unverifiable_items, warn, warnings)
import journey_graph as jg
import json_schema_lite as jsl  # noqa: E402

VALIDATOR_VERSION = "2.0.0"

CHANNELS = {"email", "push", "sms", "in_app", "whatsapp"}
ISO_WAIT = re.compile(r"^P(?!$)(?:\d+W|(\d+D)?(T(?=\d)(\d+H)?(\d+M)?(\d+S)?)?)$")
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*-[0-9]{2}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
EMDASH = re.compile(r"[—–―‒]|&mdash;|&ndash;")  # em, en, horizontal bar, figure dash (and their entities)
VARIANT_HEAD = re.compile(r"^### (?:Variant|Varyant)\b.*$", re.M)
VARIANT_JSON_FENCE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
REVIEW_STATUS_RE = re.compile(r"\*\*Review status:\*\*\s*(.+)$", re.M)
# A template metadata field line: `**<Label>:** ...` at line start — the
# grammar every step-bookkeeping field in templates/copy-output.md follows.
FIELD_LABEL = re.compile(r"^\*\*[^*\n]+:\*\*", re.M)
# the step-bookkeeping lines the template places after the Fallback (they end it)
META_LABEL = re.compile(r"^\*\*(Personalization variables used|Reviewer notes|Kullanılan değişkenler|"
                        r"Kişiselleştirme değişkenleri|İnceleme notları|Reviewer notları):\*\*", re.M | re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F900-\U0001F9FF\u2B50\u2B55\u203C\u2049]")
SHORTENER = re.compile(r"\b(bit\.ly|tinyurl\.com|goo\.gl|t\.co|ow\.ly|is\.gd|buff\.ly|cutt\.ly|rebrand\.ly)/", re.I)
SMS_OPTOUT = re.compile(r"(?<!non-)(?<!non )\b(stop|ret|iptal|unsubscribe|opt[- ]?out|çıkış|cikis)\b|almamak için|çıkmak için", re.I)
UNSAFE_HTML = re.compile(r"<\s*(script|img|iframe|svg|object|embed|style|link|meta)\b|<[^>]*\bon[a-z]+\s*=|javascript:", re.I)
REVIEWER_NOTES_RE = re.compile(r"\*\*(?:Reviewer notes|İnceleme notları):\*\*[ \t]*(.*)$", re.M)
# push's optional rich-media line (templates/copy-output.md): not a chars-table
# row (a URL has no meaningful character ceiling), so it's parsed separately.
# Checks what's statically verifiable — well-formed HTTPS + non-empty alt text —
# never the actual downloaded file size, which needs a network fetch this
# offline validator deliberately doesn't do (see knowledge/channels/push.md's
# Rich media section for the ≤1MB ceiling to apply by hand).
IMAGE_LINE = re.compile(r"^\*\*Image:\*\*[ \t]*(\S+)[ \t]*·[ \t]*\*\*Alt text:\*\*[ \t]*(.*)$", re.M)
BANNED_HEADING = re.compile(r"^## Banned outright", re.M)
SPAM_HEADING = re.compile(r"^## Spam-trigger words", re.M)
QUOTED_TERM = re.compile(r'"([^"]+)"')
# "%40 indirim", "40% off", "%45.5 indirim" ... The negative lookbehind on the
# trailing-%% alternative stops "45.5%" from being mis-split (a bare \d{1,3}
# scan finds "5%" inside it and silently drops the "45." prefix).
DISCOUNT = re.compile(r"(?:%\s*(\d{1,3}(?:[.,]\d+)?)|(?<![\d.,])(\d{1,3}(?:[.,]\d+)?)\s*%)", re.U)
DISCOUNT_CTX = re.compile(r"indirim|discount|off\b|\bsale|kupon|coupon|fırsat|kampanya|\bsave|tasarruf|percent|ucuz|cheaper|"
                          r"cash ?back|sepette|\bkazan\b", re.I | re.U)
# a percentage of something else, named right after it: "%100 pamuk", "95% of customers"
NOT_AN_OFFER = re.compile(r"\s*(?:'?[a-zıüğşöç]{1,3}\s+)?(pamuk|keten|yün|ipek|polyester|cotton|linen|wool|silk|arabica|doğal|natural|organi[ck]|"
                          r"geri dönüş|recycled|memnun|satisf|doluluk|dolu\b|full\b|complete|tamam|uptime|of (?:our |your |the )?"
                          r"(?:customers|users|people|teams|members|goal)|müşteri|kullanıcı|üye)", re.I | re.U)
TR_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90}
TR_PERCENT = re.compile(r"yüzde\s+(" + "|".join(TR_TENS) + r")\b", re.I | re.U)
GET_M_FREE = re.compile(r"(\d+)\s*alana\s*(\d+)\s*(?:bedava|hediye)|buy\s*(\d+)\s*,?\s*get\s*(\d+)\s*free", re.I)
# word-form discounts: "yüzde 40", "40 percent", "save 40", "yarı fiyatına" (50), "2 al 1 öde" ((2-1)/2)
DISCOUNT_WORD = re.compile(r"yüzde\s*(\d{1,3})|(\d{1,3})\s*percent", re.I)
HALF_PRICE = re.compile(r"yarı\s*fiyat|yarı\s*yarıya|yarıya\s*(?:in|düş)|half[- ]price|half[- ]off", re.I)
BUY_N_PAY_M = re.compile(r"(\d+)\s*al\s*(\d+)\s*öde|buy\s*(\d+)\s*(?:,\s*)?pay\s*(?:for\s*)?(\d+)", re.I)

# Fallback only — used if the compliance file is missing or its table can't be
# parsed. The real source of truth is load_default_caps() below, which reads
# knowledge/compliance/consent-and-quiet-hours.md live. A hand-copied dict here
# with no live check is exactly the drift risk that already let WhatsApp's
# copy-limit ceilings go stale (see load_channel_limits' comment below) — this
# repo's own precedent for the fix is "parse the knowledge file, don't shadow it".
_FALLBACK_CAPS = {"email": 4, "push": 5, "sms": 2, "whatsapp": 2, "in_app": 99, "total": 8}
CAPS_HEADING = re.compile(r"^## Default frequency caps", re.M)
CAPS_ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", re.M)
CAPS_SCOPE_TO_CHANNEL = {
    "email marketing": "email", "push marketing": "push", "sms marketing": "sms",
    "whatsapp marketing": "whatsapp", "all channels combined": "total",
}

_default_caps_cache = None


def _parse_weekly_cap(cell):
    """A cap cell may carry more than one cadence, e.g. '1 / user / day, 5 / week'
    — check_portfolio works in weekly units only, so pull the figure paired with
    'week', not just the first number in the cell (which would silently grab the
    daily figure instead)."""
    for segment in cell.split(","):
        if "week" in segment:
            m = re.search(r"(\d+)", segment)
            if m:
                return int(m.group(1))
    return None


def load_default_caps():
    """{channel: weekly cap}, parsed live from consent-and-quiet-hours.md's
    'Default frequency caps' table so this script can never silently drift from
    the knowledge file it claims to enforce. in_app has no row in that table (an
    in-app message only shows while the user is already present, so it carries
    none of the annoyance-while-absent risk the cap exists to bound) — it keeps
    the fallback constant instead."""
    global _default_caps_cache
    if _default_caps_cache is not None:
        return _default_caps_cache
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "..", "knowledge", "compliance", "consent-and-quiet-hours.md")
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        warn(f"{path} not found — falling back to hardcoded default caps")
        _default_caps_cache = dict(_FALLBACK_CAPS)
        return _default_caps_cache
    m = CAPS_HEADING.search(text)
    if not m:
        warn(f"{path}: 'Default frequency caps' section not found — falling back to hardcoded default caps")
        _default_caps_cache = dict(_FALLBACK_CAPS)
        return _default_caps_cache
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    section = rest[: nxt.start()] if nxt else rest
    caps = {"in_app": _FALLBACK_CAPS["in_app"]}
    for row in CAPS_ROW.finditer(section):
        channel = CAPS_SCOPE_TO_CHANNEL.get(row.group(1).strip().lower())
        if not channel:
            continue  # header/separator row or a scope this parser doesn't map
        cap = _parse_weekly_cap(row.group(2))
        if cap is not None:
            caps[channel] = cap
    missing = set(_FALLBACK_CAPS) - set(caps)
    if missing:
        warn(f"{path}: table parse produced no value for {sorted(missing)} — using fallback for those")
        for k in missing:
            caps[k] = _FALLBACK_CAPS[k]
    _default_caps_cache = caps
    return caps


QUIET = False


def ok(msg):
    if not QUIET:
        print(f"  ok: {msg}")


def channel_rule_src(channel):
    """Rule-source pointer for a channel-derived limit: the channel file is
    where the ceiling comes from (load_channel_limits parses its frontmatter),
    so that's where the fixer should look — not a search over knowledge/."""
    if channel:
        chfile = "in-app" if channel == "in_app" else channel
        return f"knowledge/channels/{chfile}.md § frontmatter limits + Hard rules"
    return "templates/copy-output.md § chars table"


# ---------------------------------------------------------------- journeys
def schema_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "templates", "journey.schema.json")


_schema_cache = None


def load_schema():
    """Read+parse journey.schema.json once and reuse it — check_journey()
    runs once per journey file (e.g. 'all' mode over a whole output dir),
    and re-reading the same schema file from disk every time is pure waste."""
    global _schema_cache
    if _schema_cache is None:
        with open(schema_path(), encoding="utf-8") as f:
            _schema_cache = json.load(f)
    return _schema_cache


def check_journey(path):
    print(f"== journey: {path}")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception as e:  # noqa: BLE001
        fail(f"{path}: invalid JSON: {e}")
        return

    # 1. schema (json_schema_lite: same check on every machine, no pip install)
    errs = jsl.iter_errors(load_schema(), doc)
    for e in errs[:8]:
        fail(f"{path}: schema: {'/'.join(map(str, e.path))}: {e.message}",
             src="templates/journey.schema.json")
    if len(errs) > 8:
        # The cap keeps a badly-malformed document's output readable; say that
        # more exist, so they aren't discovered one re-run at a time.
        fail(f"{path}: schema: ...and {len(errs) - 8} more schema violation(s) not shown (fix the above and re-run to see the rest)")
    if errs:
        # semantic checks assume the schema's shapes; running them on a malformed
        # document only turns a clear FAIL list into a traceback
        print("  (semantic checks skipped until the schema errors above are fixed)")
        return
    ok("schema valid")

    # 2. id / version
    if "id" in doc and not ID_RE.match(str(doc["id"])):
        fail(f"{path}: id '{doc.get('id')}' violates <sector>-<pattern>-<nn>",
             src="CLAUDE.md § Conventions (journey IDs)")
    if "version" not in doc:
        warn(f"{path}: no 'version' field — bump-on-change tracking impossible")
    elif not SEMVER.match(str(doc["version"])):
        fail(f"{path}: version '{doc['version']}' is not SemVer")

    # 2b. pattern must name a real file — JSON Schema can only check this is a
    # non-empty string, not that knowledge/journey-patterns/<pattern>.md exists;
    # the same class of cross-reference scripts/validate.sh already runs for
    # industries' pattern_priorities, applied here to the generated journey itself.
    # Once the file is known to exist, two more business-logic facts live only
    # there, not in this schema: the pattern's own canonical stage, and its
    # depth_range — "does this many steps make sense for this pattern" is a
    # question no static JSON Schema can answer, since the answer depends on
    # a *different* file's own frontmatter, not a fixed rule.
    pattern_fm = ""
    pat = doc.get("pattern")
    if pat:
        here = os.path.dirname(os.path.abspath(__file__))
        pattern_path = os.path.join(here, "..", "knowledge", "journey-patterns", f"{pat}.md")
        if not os.path.isfile(pattern_path):
            fail(f"{path}: pattern '{pat}' has no knowledge/journey-patterns/{pat}.md — unknown pattern")
        else:
            try:
                pattern_fm = open(pattern_path, encoding="utf-8").read().split("---")[1]
            except (OSError, IndexError):
                pattern_fm = ""
            stage_m = re.search(r"^stage:\s*(\S+)", pattern_fm, re.M)
            if stage_m and doc.get("stage") and stage_m.group(1) != doc["stage"]:
                fail(
                    f"{path}: stage '{doc['stage']}' != {pat}.md's own stage "
                    f"'{stage_m.group(1)}' — a journey's stage should match the pattern it's built from"
                )
            range_m = re.search(r"^depth_range:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", pattern_fm, re.M)
            n_steps = len(doc.get("steps", []))
            if range_m and n_steps and not jg.is_v2(doc):
                lo, hi = int(range_m.group(1)), int(range_m.group(2))
                if not (lo <= n_steps <= hi):
                    fail(
                        f"{path}: {n_steps} steps is outside {pat}.md's own depth_range [{lo}, {hi}] — "
                        f"either the depth class was miscomputed or this pattern isn't the right fit"
                    )

    if jg.is_v2(doc):
        check_journey_v2(path, doc, pattern_fm)
        return
    _report(path, jg.analyze_legacy(doc))

    # 3. constraints vs steps (compliance-class: hard fail)
    cons = doc.get("constraints") or {}
    allowed_declared = isinstance(cons.get("allowed_channels"), list)
    allowed = set(cons.get("allowed_channels") or [])
    for step in doc.get("steps", []):
        ch = step.get("channel")
        if ch not in CHANNELS:
            fail(f"{path}: step {step.get('index')}: unknown channel '{ch}'")
        elif allowed_declared and ch not in allowed:
            fail(
                f"{path}: step {step.get('index')}: channel '{ch}' not in "
                f"constraints.allowed_channels {sorted(allowed)} — Channel Consent Violation",
                src="brand config channels_live (output/brands/<brand>.md) → portfolio constraints",
            )
        w = step.get("wait", "")
        if w and not ISO_WAIT.match(w):
            fail(f"{path}: step {step.get('index')}: wait '{w}' is not a supported ISO 8601 duration")

    # 4. KPIs: exactly-one primary, guardrail recommended
    kpis = doc.get("kpis", [])
    prim = [k for k in kpis if k.get("type") == "primary"]
    if len(prim) != 1:
        fail(f"{path}: expected exactly 1 primary KPI, found {len(prim)}")
    if not any(k.get("type") == "guardrail" for k in kpis):
        warn(f"{path}: no guardrail KPI")

    # 5. flow tree text is customer/canvas-facing (rendered directly into the
    # Mermaid diagram and the canvas the marketer/customer reads) — unlike the
    # flat steps[]/objective/kpis fields, which this repo's own production data
    # already writes in English as internal design language (see
    # tr_diacritic_stripped_hits' docstring), so only flow is checked here.
    flow = doc.get("flow")
    if flow:
        hits = []

        def _walk_flow(node):
            if not isinstance(node, dict):
                return
            hits.extend(tr_diacritic_stripped_hits(node.get("title")))
            hits.extend(tr_diacritic_stripped_hits(node.get("tag")))
            for row in node.get("rows", []) or []:
                hits.extend(tr_diacritic_stripped_hits(row.get("html")))
            for child in node.get("children", []) or []:
                _walk_flow(child.get("node"))

        _walk_flow(flow)
        if hits:
            sample = ", ".join(sorted(set(h.lower() for h in hits))[:8])
            fail(
                f"{path}: flow tree text reads like Turkish with dropped diacritics "
                f"(found: {sample}) — flow.title/tag/rows[].html is customer-facing "
                f"canvas text; preserve every diacritic"
            )


def _report(path, F):
    """Route journey_graph findings into the shared fail/warn/unverifiable lists."""
    for level, msg, critical in F.items:
        if level == "error":
            fail(f"{path}: {msg}")
        elif level == "warning":
            warn(f"{path}: {msg}")
        else:
            unverifiable(f"{path}: {msg}", critical=critical)


def _caps_window():
    return 7 * jg.DAY


def check_journey_v2(path, doc, pattern_fm, inventory=None, report=True):
    """Schema 2.0 semantics: graph, timing anchors, decisions, exits, measurement,
    events, frequency. Returns the analysis dict so portfolio mode can reuse it."""
    res = jg.analyze(doc, inventory=inventory, window=_caps_window())
    F = res["findings"]
    prim = [k for k in doc.get("kpis") or [] if isinstance(k, dict) and k.get("type") == "primary"]
    if len(prim) != 1:
        F.error(f"journey has {len(prim)} primary KPI(s); exactly one is required (the success measure)")
    cap = (doc.get("constraints") or {}).get("max_discount_pct")
    if isinstance(cap, (int, float)):
        for n in doc.get("nodes") or []:
            disp = n.get("display") or {}
            for txt in (n.get("intent"), disp.get("title")):
                over = [v for v, sure in percent_offers(str(txt or "")) if sure and v > cap] + [
                    v for v in _word_discounts(str(txt or "")) if v > cap]
                if over:
                    F.error(f"node '{n.get('id')}': offers %{max(over):g}, over the %{cap:g} limit in "
                            f"constraints.max_discount_pct (Discount Limit Violation)")
                    break
    if pattern_fm:
        range_m = re.search(r"^depth_range:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", pattern_fm, re.M)
        n = res["max_msgs_on_path"]
        if range_m and res["structure_ok"]:
            lo, hi = int(range_m.group(1)), int(range_m.group(2))
            if n > hi or n == 0:
                F.error(f"longest path has {n} sends, outside {doc.get('pattern')}.md's depth_range [{lo}, {hi}]")
            elif n < lo:  # the class is a ceiling, not a quota
                F.warn(f"longest path has {n} sends, fewer than {doc.get('pattern')}.md's usual minimum {lo}; state why "
                       f"in the doc (for example, a shorter version after a test showed harm)")
    if res["structure_ok"]:  # counts only marketing-purpose sends, whatever the journey class
        caps = load_default_caps()
        certain = res.get("freq_certain", {})
        ppd = res.get("push_per_day", 0)
        if ppd > 1:
            msg = f"worst path sends {ppd} push messages inside one day, over the cap of 1 per day"
            if res.get("push_per_day_certain", 0) > 1:
                F.error(msg + " (Frequency Cap Violation: two marketing pushes less than 13h apart can only land on "
                        "the same day inside the 09:00-22:00 window)")
            else:
                F.unverifiable(msg + " (within 24h; whether they share a calendar day depends on the send clock)",
                               critical=False)
        for ch, v in res["freq"].items():
            cap = caps.get(ch)
            if cap is not None and v > cap:
                msg = (f"worst path sends {v} {ch} message(s) inside a rolling 7-day window, over the cap of {cap}")
                if certain.get(ch, 0) > cap or not res["freq_has_unknown"]:
                    F.error(msg + " (Frequency Cap Violation)")
                else:
                    F.unverifiable(msg + " (upper bound: some send times are not computable)")
        for ch, v in res.get("freq_reentry", {}).items():
            cap = caps.get(ch)
            if cap is not None and v > cap and res["freq"].get(ch, 0) <= cap:
                F.error(f"two back-to-back instances put {v} {ch} message(s) inside a rolling 7-day window, over the "
                        f"cap of {cap}: reentry allows a new instance with no cooldown (Frequency Cap Violation)")
    if report:
        _report(path, F)
        if res["structure_ok"] and not any(l == "error" for l, _, _ in F.items):
            ok(f"schema 2.0 · {doc.get('readiness', '?')}: {len(res['paths'])} path(s), max {res['max_msgs_on_path']} sends on a path, "
               f"worst 7-day load {dict(sorted(res['freq'].items()))}")
    return res


def compact_timeline(path):
    """One line per path, findings not repeated (they were reported by the check)."""
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return
    if not jg.is_v2(doc):
        return
    res = jg.analyze(doc, window=_caps_window())
    seen = set()
    for i, tl in enumerate(res["timelines"], 1):
        line = " ".join(f"{nid}@{jg.fmt(t)}" + (f"({res['by_id'][nid].get('channel')})"
                        if res["by_id"][nid].get("kind") == "message" else "")
                        for nid, _, t in tl if res["by_id"][nid].get("kind") in ("message", "decision"))
        if line not in seen:
            seen.add(line)
            print(f"  path {i}: {line}")
    print(f"  worst rolling 7-day load: {dict(sorted(res['freq'].items()))}")


def print_timeline(path):
    doc = json.load(open(path, encoding="utf-8"))
    if not jg.is_v2(doc):
        fe, ch = jg.legacy_timelines(doc)
        print(f"== timeline (legacy 1.x, two readings): {path}")
        for (s, a), (_, b) in zip(fe, ch):
            print(f"  step {s.get('index')} {s.get('channel')}: from entry @ {jg.fmt(a)} · chained @ {jg.fmt(b)}")
        return
    res = jg.analyze(doc, window=_caps_window())
    print(f"== timeline: {path}")
    for i, tl in enumerate(res["timelines"], 1):
        route = " > ".join(f"{nid}" + (f" [{lab}]" if lab else "") for nid, lab in res["paths"][i - 1])
        print(f"path {i}: {route}")
        for nid, lab, tsec in tl:
            n = res["by_id"][nid]
            if n.get("kind") == "message":
                print(f"  {nid} @ {jg.fmt(tsec)}  {n.get('channel')}")
            elif n.get("kind") == "decision":
                print(f"  {nid} @ {jg.fmt(tsec)}  decision on {(n.get('signal') or {}).get('name')}")
    print(f"worst rolling 7-day load: {dict(sorted(res['freq'].items()))}")
    _report(path, res["findings"])


# ------------------------------------------------------------------- copy
# | Field | Content | Chars | Limit |, Limit as "≤ 50" or a range "20–50" (min–max)
ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*(\d+)\s*\|\s*[≤<=]*\s*(?:(\d+)\s*[–—-]\s*)?(\d+)\s*\|\s*$")
TABLE_ROW = re.compile(r"^\|(.+)\|\s*$")
# "## Step 1 — email (`step-1`)" / "## Adım 1 · Email · +1sa" — channel is the
# Field ceilings are channel-specific (push != in-app != email), so every
# row's channel must be known before its limit can be checked. The channel is
# resolved against the CLOSED channel vocabulary, not "first word after a
# separator": the old lazy-separator capture read a title word as the channel
# whenever a heading drifted from the template contract ("## Step 1 — Deneme
# bitiyor — email" → channel "Deneme"), and a garbage channel silently
# disabled every canonical-ceiling check for that step — including the SMS
# UCS-2 70-char compliance ceiling — with no warning, because channel wasn't
# None. A closed-set scan survives drifted headings (the channel word is
# found wherever it sits) and turns a truly channel-less heading into
# channel=None, which the per-row "no detected channel" warning already
# reports loudly. Last match wins: the contract puts the channel token at the
# end, after the title, so a title that merely mentions a channel word
# ("Push izni hatırlatma — email") resolves to the trailing real channel.
STEP_HEAD = re.compile(r"^## (?:Step|Adım)\b", re.M)
CHANNEL_TOKEN = re.compile(r"\b(email|e-?mail|e-?posta|push|bildirim|sms|in[_-]app|inapp|uygulama içi|whatsapp)\b", re.I)
CHANNEL_ALIASES = {"in-app": "in_app", "inapp": "in_app", "app-push": "push", "e-mail": "email", "eposta": "email",
                   "e-posta": "email", "bildirim": "push", "uygulama içi": "in_app"}


def channel_of_heading(line):
    """Resolve a step heading's channel from the closed vocabulary, or None."""
    hits = CHANNEL_TOKEN.findall(re.sub(r"`[^`]*`", "", line))  # a step id like `push-retry` is not the channel
    if not hits:
        return None
    tok = hits[-1].lower()
    tok = CHANNEL_ALIASES.get(tok, tok).replace("-", "_")
    return CHANNEL_ALIASES.get(tok, tok)

# Canonical per-field ceilings, one dict per channel — parsed LIVE from each
# knowledge/channels/<slug>.md's own frontmatter `limits:` block, never
# duplicated here by hand. A hand-maintained shadow copy is exactly the kind
# of drift that let WhatsApp's header/button-label ceilings go unenforced:
# whatsapp.md's own "Hard rules" already declared header <= 60 and
# button_label <= 25, but a second, separately-maintained dict here simply
# never got updated to match — so those two fields silently skipped the
# channel-ceiling check entirely (see canonical_limit's "unparsed" fallback).
# Keying by channel (not just field name) still matters: push's real
# title/body ceilings (40/120, push.md) are much tighter than in-app's
# (60/90-140, in-app.md) or email's (350, email.md) — a flat "title"/"body"
# table let push copy silently pass at the wrong channel's looser ceiling.
LIMITS_HEADING = re.compile(r"^limits:\s*$", re.M)
LIMIT_ENTRY = re.compile(r"^\s*([a-z_]+):\s*\{([^}]*)\}\s*$", re.M)
# Frontmatter key -> canonical (channel-agnostic) field name matched by the
# copy-doc table rows below; a key not listed here is already canonical.
LIMIT_KEY_ALIASES = {
    "cta_label": "cta", "body_modal": "body (modal)", "body_banner": "body (banner)",
    "button_label": "button",
}

_channel_limits_cache = None
_channel_mins = {}


def load_channel_limits():
    """{channel: {field: max_chars}}, parsed from every knowledge/channels/*.md's
    frontmatter `limits:` block. Only entries with `unit: chars` count as a
    character ceiling — in-app's `ctas: {max: 2, ...}` is a button COUNT, not a
    length, and has no `unit` key, which is what excludes it here. Cached: this
    runs once per validator invocation, not once per row checked."""
    global _channel_limits_cache
    if _channel_limits_cache is not None:
        return _channel_limits_cache
    here = os.path.dirname(os.path.abspath(__file__))
    limits = {}
    for path in sorted(glob.glob(os.path.join(here, "..", "knowledge", "channels", "*.md"))):
        base = os.path.splitext(os.path.basename(path))[0]
        if base == "_template":
            continue
        channel = "in_app" if base == "in-app" else base
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        m = LIMITS_HEADING.search(text)
        if not m:
            continue
        rest = text[m.end():]
        fence = re.search(r"^---\s*$", rest, re.M)
        block = rest[: fence.start()] if fence else rest
        chan_limits = {}
        for entry in LIMIT_ENTRY.finditer(block):
            key, body = entry.group(1), entry.group(2)
            if not re.search(r"unit:\s*chars", body):
                continue
            mx = re.search(r"max:\s*(\d+)", body)
            if not mx:
                continue
            chan_limits[LIMIT_KEY_ALIASES.get(key, key)] = int(mx.group(1))
            mn = re.search(r"min:\s*(\d+)", body)
            if mn:
                _channel_mins.setdefault(channel, {})[LIMIT_KEY_ALIASES.get(key, key)] = int(mn.group(1))
        limits[channel] = chan_limits
    _channel_limits_cache = limits
    return limits


# Turkish field names -> canonical (channel-agnostic) English field name.
FIELD_ALIASES = {
    "konu": "subject", "ön izleme": "preheader", "önizleme": "preheader", "gövde": "body", "metin": "body",
    "subject line": "subject", "subject / title": "subject", "konu satırı": "subject", "e-posta konusu": "subject",
    "push title": "title", "bildirim başlığı": "title", "preheader / body": "preheader", "mesaj": "body", "message": "body",
    "mesaj metni": "body", "message body": "body", "buttons": "button", "butonlar": "button", "buton metni": "cta",
    "başlık": "title", "buton": "cta", "birincil buton": "primary cta",
    "ikincil buton": "secondary cta", "gövde (banner)": "body (banner)",
    "gövde (modal)": "body (modal)",
}
# knowledge/channels/sms.md rule 2: the GSM 03.38 default alphabet decides the
# encoding. It has capital Ç but NOT lowercase ç; ö/ü/Ö/Ü are in it; ş/ğ/ı/İ
# are not. Any character outside the default + extension tables forces UCS-2
# (70 per segment, counted in UTF-16 code units, so an emoji costs 2).
# Extension characters stay GSM-7 but cost two septets each.
GSM7_DEFAULT = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM7_EXTENSION = set("^{}\\[~]|€\f")


def sms_units(text):
    """(encoding, units) for one SMS body: GSM-7 septets or UCS-2 code units."""
    if all(c in GSM7_DEFAULT or c in GSM7_EXTENSION for c in text):
        return "gsm7", sum(2 if c in GSM7_EXTENSION else 1 for c in text)
    return "ucs2", len(text.encode("utf-16-le")) // 2


NO_CEILING = {"template category", "category", "kategori", "şablon kategorisi", "image", "görsel", "alt text"}


def field_key(field):
    f = re.sub(r"\s+", " ", tr_fold(field).replace("*", "")).strip()
    return FIELD_ALIASES.get(f, f)


def canonical_limit(field, channel=None, content=""):
    f = field_key(field)
    ch = CHANNEL_ALIASES.get(tr_fold(channel).strip(), tr_fold(channel).strip()) if channel else None
    limits = load_channel_limits()
    if ch == "sms" and f == "body":
        # sms.md declares both ceilings by name (body=160 GSM-7, body_unicode=70
        # UCS-2); the choice between them is the one genuinely dynamic bit
        # (depends on the content itself), so it stays code, not frontmatter.
        sms = limits.get("sms", {})
        enc, _ = sms_units(content)
        return sms.get("body_unicode", 70) if enc == "ucs2" else sms.get("body", 160)
    if ch and ch in limits:
        chan_limits = limits[ch]
        if f in chan_limits:
            return chan_limits[f]
        # "primary cta"/"secondary cta" (templates/copy-output.md's in-app field
        # set: Title, Body, Primary CTA, Secondary CTA) are the same ceiling as
        # plain "cta" wherever a channel file declares only one cta_label limit
        # for both button slots, which is every channel today.
        if f in ("primary cta", "secondary cta"):
            return chan_limits.get("cta")
        if ch == "in_app" and f == "body":
            return chan_limits.get("body (modal)") or chan_limits.get("body (banner)")
        if ch == "whatsapp" and f == "cta":
            return chan_limits.get("button")
        return None
    # Channel unparsed/unknown: don't guess by scanning every channel's
    # dict — that's exactly the cross-channel mismatch this function exists
    # to prevent (push matching in-app's looser ceiling, etc).
    return None


_banned_terms_cache = {}


def _banned_match_fold(s):
    """Casefold for banned-term matching only. tr_fold() fixes İ's Unicode
    over-expansion, but a caps-lock banned word ("KAZANDINIZ") uses plain ASCII
    I for what should fold to dotless ı, and Python's locale-blind .lower()
    takes it to dotted i instead — silently missing the match against a lexicon
    entry stored dotless (verified: tr_fold('KAZANDINIZ') != tr_fold('kazandınız')).
    Collapsing i/ı (already merged with İ/I by tr_fold) to one symbol sidesteps
    the ambiguity for this narrow use. tr_fold itself is left untouched — its
    other callers (field/channel alias lookup) don't hit this ambiguity."""
    return tr_fold(s).replace("ı", "i")


def _quoted_terms_in_section(file_path, heading_re):
    """Pull the double-quoted literal phrases out of a knowledge file's banned/spam
    section. These are the unambiguous exact-match terms; the same section's
    unquoted prose (all-caps words, more than one exclamation mark, "tıklayın" as
    a bare CTA) is a rule needing judgment, not a literal string — it stays a
    reviewer call, this function makes no claim to check it."""
    if file_path in _banned_terms_cache:
        return _banned_terms_cache[file_path]
    try:
        text = open(file_path, encoding="utf-8").read()
    except OSError:
        _banned_terms_cache[file_path] = None
        return None
    m = heading_re.search(text)
    if not m:
        _banned_terms_cache[file_path] = []
        return []
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    section = rest[: nxt.start()] if nxt else rest
    terms = [_banned_match_fold(t) for t in QUOTED_TERM.findall(section)]
    _banned_terms_cache[file_path] = terms
    return terms


def banned_terms_for(sector, channel):
    """Quoted banned/spam terms applicable to one copy block: the sector lexicon's
    'Banned outright' list always applies; email additionally carries its own
    'Spam-trigger words' (a deliverability concept tied to email's spam-folder
    mechanics — no other channel file has an equivalent section)."""
    here = os.path.dirname(os.path.abspath(__file__))
    terms = []
    if sector:
        found = _quoted_terms_in_section(
            os.path.join(here, "..", "knowledge", "lexicons", f"{sector}.md"), BANNED_HEADING
        )
        if found is None:
            warn(f"no lexicon file found for sector '{sector}' — banned-word check skipped")
        else:
            terms += found
    if channel == "email":
        found = _quoted_terms_in_section(
            os.path.join(here, "..", "knowledge", "channels", "email.md"), SPAM_HEADING
        )
        if found:
            terms += found
    return terms


# variables the triggering event itself carries (templates/copy-output.md § Fallback): they can't be
# absent independently of the send, unlike profile attributes such as {{first_name}}
TRIGGER_SAFE_VARS = {"invoice_number", "invoice_id", "order_id", "order_number", "tracking_number", "amount_due",
                     "due_date", "grace_end_date", "policy_number", "item_name", "otp_code", "verification_code"}


def _system_safe(var, block):
    """A fallback may keep a variable the trigger itself supplies (templates/copy-output.md):
    accepted only when the step marks it `system-safe` / `sistem-güvenli` by name."""
    if var.strip() in TRIGGER_SAFE_VARS:
        return True
    return bool(re.search(rf"\{{\{{{re.escape(var)}\}}\}}[^\n]*(system[- ]safe|sistem[- ]güvenli)|"
                          rf"(system[- ]safe|sistem[- ]güvenli)[^\n]*\{{\{{{re.escape(var)}\}}\}}", block, re.I))


def _word_discounts(line):
    vals = [float(m.group(1) or m.group(2)) for m in DISCOUNT_WORD.finditer(line)
            if DISCOUNT_CTX.search(line[max(0, m.start() - 40): m.end() + 40])]
    if HALF_PRICE.search(line):
        vals.append(50.0)
    for m in BUY_N_PAY_M.finditer(line):
        n, k = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)), int(m.group(4)))
        if n > k > 0:
            vals.append(round((n - k) / n * 100, 1))
    for m in GET_M_FREE.finditer(line):
        n, k = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)), int(m.group(4)))
        if n + k:
            vals.append(round(k / (n + k) * 100, 1))
    vals += [float(TR_TENS[m.group(1).lower()]) for m in TR_PERCENT.finditer(line)
             if DISCOUNT_CTX.search(line[max(0, m.start() - 40): m.end() + 40])]
    return vals


def percent_offers(line):
    """[(value, certain)] for the percentages of a line that are, or may be, a price cut."""
    out = []
    for m in DISCOUNT.finditer(line):
        if NOT_AN_OFFER.match(line, m.end()):
            continue
        near = line[max(0, m.start() - 40): m.end() + 40]
        minus = line[max(0, m.start() - 1): m.start()] in ("-", "−")
        out.append((float((m.group(1) or m.group(2)).replace(",", ".")), bool(minus or DISCOUNT_CTX.search(near))))
    return out


def _journey_discount_cap(copy_path):
    """The journey JSON next to the copy (output/<project>/<id>.json for _copy/<id>.md) carries
    constraints.max_discount_pct so the ceiling holds even when no flag is passed."""
    jid = os.path.splitext(os.path.basename(copy_path))[0]
    for cand in (os.path.join(os.path.dirname(copy_path), "..", f"{jid}.json"),
                 os.path.join(os.path.dirname(copy_path), f"{jid}.json")):
        try:
            d = json.load(open(cand, encoding="utf-8"))
            v = (d.get("constraints") or {}).get("max_discount_pct")
            if v is not None:
                return float(v)
        except (OSError, ValueError, AttributeError):
            continue
    return None


def _step_purposes(copy_path):
    """[purpose, ...] of the journey's message nodes in order, from the JSON next to the copy doc, or []."""
    jid = os.path.splitext(os.path.basename(copy_path))[0]
    for cand in (os.path.join(os.path.dirname(copy_path), "..", f"{jid}.json"),
                 os.path.join(os.path.dirname(copy_path), f"{jid}.json")):
        try:
            d = json.load(open(cand, encoding="utf-8"))
            return [n.get("purpose") for n in d.get("nodes") or [] if n.get("kind") == "message"]
        except (OSError, ValueError, AttributeError):
            continue
    return []


VALID_VAR = re.compile(r"\{\{\s*[^{}]+?\s*\}\}")
VARS_LINE = re.compile(r"^\*\*(?:Personalization variables used|Kullanılan değişkenler):\*\*(.*)$", re.M)


def check_copy(path, max_discount=None, sector=None):
    print(f"== copy: {path}")
    try:
        text = open(path, encoding="utf-8").read()
    except Exception as e:  # noqa: BLE001
        fail(f"{path}: unreadable: {e}")
        return

    # Per-step fallback presence: a step whose variants use {{vars}} must
    # carry a "### Fallback" section — otherwise a missing variable ships as
    # literal "Merhaba {{first_name}}". (Reviewer judges quality; code checks
    # presence, which is exactly the class of miss models make.)
    step_re = STEP_HEAD
    fallback_heading_re = re.compile(r"^### (?:Fallback|Yedek)\b.*$", re.M)
    if max_discount is None:
        max_discount = _journey_discount_cap(path)
        if max_discount is None:
            warn(f"{path}: no discount ceiling (--max-discount, or the journey's constraints.max_discount_pct): "
                 f"the discount check did not run")
    if not sector:
        warn(f"{path}: no --sector: the sector's banned words were not checked")
    next_heading_re = re.compile(r"^#{2,3} ", re.M)
    steps = step_re.split(text)[1:] if step_re.search(text) else []
    starts = [m.start() for m in step_re.finditer(text)]
    purposes = _step_purposes(path)
    if len(purposes) != len(steps):
        purposes = []  # steps and sends don't line up one to one: don't guess which is which
    for idx, block in enumerate(steps):
        line_no = text[: starts[idx]].count("\n") + 1
        service = bool(purposes) and purposes[idx] not in jg.MARKETING_PURPOSES
        cells = [m.group(2) for m in map(ROW.match, block.splitlines()) if m]
        declared = set()
        for m in VARS_LINE.finditer(block):
            declared |= {v.strip("{} ") for v in VALID_VAR.findall(m.group(1))}
        for c in cells:
            left = VALID_VAR.sub("", c)
            if "{" in left or "}" in left:
                fail(f"{path}:{line_no}: broken placeholder in '{c[:60]}'; variables are written {{{{name}}}}, two braces "
                     f"on each side (Broken Variable Violation)", src="templates/copy-output.md § variables")
            unknown = sorted({v.strip("{} ") for v in VALID_VAR.findall(c)} - declared)
            if declared and unknown:
                warn(f"{path}:{line_no}: {', '.join(unknown)} used but not listed under 'Personalization variables used': "
                     f"a typo, or a missing line", src="templates/copy-output.md")
            promo = service and jg.PROMO_STRICT.search(c)
            if promo:
                fail(f"{path}:{line_no}: promotion ({promo.group(0)!r}) inside a {purposes[idx]} message; it makes the "
                     f"whole message marketing (Purpose Violation)",
                     src="knowledge/compliance/consent-and-quiet-hours.md § Transactional vs marketing")
        has_var = re.search(r"\{\{[^}]+\}\}", block)
        fb = fallback_heading_re.search(block)
        if has_var and not fb:
            fail(
                f"{path}:{line_no}: step uses personalization variables but has no "
                f"'### Fallback' section — Missing Fallback Violation",
                src="templates/copy-output.md § Fallback (shortest safe version, no variables)",
            )
        elif fb:
            # A heading isn't the same claim as a working fallback — the
            # section's own content still has to be free of {{vars}} that
            # aren't system-safe, or it's the exact failure mode ("Merhaba
            # {{first_name}}") wearing a Fallback label. Bound the section to
            # the next ##/### heading (or end of block), never the whole step.
            rest = block[fb.end():]
            nxt = next_heading_re.search(rest)
            fb_body = rest[: nxt.start()] if nxt else rest
            # The template places step-metadata field lines (`**Personalization
            # variables used:** ...`, `**Reviewer notes:** ...`) directly after
            # the Fallback section with no heading between — so a heading-only
            # bound swallows them into fb_body, and their {{var}} mentions
            # false-positive as "fallback still contains a variable". Confirmed
            # against the repo's own reference output (evals/out/27's copy doc
            # failed on its variables-used line while its actual fallback text
            # was variable-free). Metadata lines are step bookkeeping, not
            # sendable fallback content: stop fb_body at the first bold
            # field-label line.
            lbl = META_LABEL.search(fb_body)
            if lbl:
                fb_body = fb_body[: lbl.start()]
            fb_line0 = line_no + block[: fb.start()].count("\n")
            for k, fl in enumerate(fb_body.splitlines()):
                if fl.strip().startswith("|---") or not fl.strip():
                    continue
                rm = ROW.match(fl)
                if rm:
                    fl = rm.group(2)  # table rows are checked as rows below; only their content is copy
                    if EMDASH.search(fl) or UNSAFE_HTML.search(fl):
                        continue
                elif fl.lstrip().startswith("|"):
                    continue
                if EMDASH.search(fl):
                    fail(f"{path}:{fb_line0 + k}: Fallback text contains an em/en dash — banned in customer copy")
                if UNSAFE_HTML.search(fl):
                    fail(f"{path}:{fb_line0 + k}: Fallback text contains HTML/script markup — never allowed in copy")
            fb_vars = [v for v in re.findall(r"\{\{([^}]+)\}\}", fb_body) if not _system_safe(v, block)]
            if fb_vars:
                fb_line = line_no + block[: fb.start()].count("\n")
                fail(
                    f"{path}:{fb_line}: Fallback section itself still contains "
                    f"{{{{{fb_vars[0]}}}}} — a fallback with a non-system-safe variable "
                    f"isn't a fallback, it's the same failure with an extra heading "
                    f"(Missing Fallback Violation)",
                    src="templates/copy-output.md § Fallback (shortest safe version, no variables)",
                )

        # Rich-media image line (push, optional — templates/copy-output.md):
        # not part of the chars-table, so parsed on its own. Checks only what's
        # statically verifiable — HTTPS + non-empty alt text — never actual file
        # size, which needs a network fetch this validator deliberately skips.
        img = IMAGE_LINE.search(block)
        if img:
            img_line = line_no + block[: img.start()].count("\n")
            url, alt = img.group(1).strip(), img.group(2).strip()
            if url not in ("—", "-"):
                if not url.startswith("https://"):
                    fail(f"{path}:{img_line}: Image URL '{url}' is not HTTPS — Insecure Image Reference Violation",
                         src="templates/copy-output.md § rich-media image line")
                if not alt:
                    fail(f"{path}:{img_line}: Image present but Alt text is empty — Missing Image Alt Text Violation",
                         src="templates/copy-output.md § rich-media image line")

        # Variant metadata: copy-reviewer's checklist already treats missing
        # strategy/hypothesis as a FIX, but that was pure human judgment with
        # no code backstop — the same class of miss code catches faster and
        # more reliably elsewhere in this file. A JSON fence right after a
        # "### Variant" heading must parse and carry non-empty strategy +
        # hypothesis strings; lifecycle-results reads these labels verbatim
        # when scoring test outcomes, so a malformed or empty one silently
        # breaks that downstream scoring, not just this doc's completeness.
        variants = list(VARIANT_HEAD.finditer(block))
        if len(variants) < 2 and not re.search(r"single[- ]variant|tek varyant", block, re.I):
            warn(f"{path}:{line_no}: step has {len(variants)} variant(s); copy normally carries Variant A and B "
                 f"(different angles) — state why a step is single-variant",
                 src="templates/copy-output.md (Variants A/B differ in angle)")
        step_channel = channel_of_heading(text[starts[idx]:].split("\n", 1)[0])
        for vi, vm in enumerate(variants):
            v_end = variants[vi + 1].start() if vi + 1 < len(variants) else (fb.start() if fb and fb.start() > vm.start() else len(block))
            vblock = block[vm.end():v_end]
            vrows = [ROW.match(ln) for ln in vblock.splitlines()]
            vrows = [r for r in vrows if r and r.group(1).strip().lower() not in ("field", "alan")]
            ctas = [r for r in vrows if re.match(r"(primary\s+)?(cta|buton|button)\b", tr_fold(r.group(1)).strip())]
            if step_channel == "email" and len(ctas) > 1:
                fail(f"{path}:{line_no + block[:vm.start()].count(chr(10))}: email variant has {len(ctas)} CTA rows; "
                     f"exactly one primary CTA (Double CTA Violation)", src="knowledge/channels/email.md rule 3")
            for r in vrows:
                fld, content = tr_fold(r.group(1)).strip(), r.group(2)
                n_emoji = len(EMOJI.findall(content))
                where = f"{path}:{line_no + block[:vm.start()].count(chr(10))}"
                if step_channel == "sms" and n_emoji:
                    fail(f"{where}: SMS '{r.group(1)}' contains emoji — none allowed (Emoji Violation)",
                         src="knowledge/channels/sms.md")
                if step_channel == "push" and (n_emoji > 1 or EMOJI.match(content.strip())):
                    fail(f"{where}: push '{r.group(1)}' has {n_emoji} emoji or starts with one — max 1, never first "
                         f"(Emoji Violation)", src="knowledge/channels/push.md")
                if step_channel == "email" and fld in ("subject", "konu") and n_emoji > 1:
                    fail(f"{where}: email subject has {n_emoji} emoji — max 1 (Emoji Violation)",
                         src="knowledge/channels/email.md rule 7")
                if step_channel == "email" and re.match(r"(cta|buton)", fld) and n_emoji:
                    fail(f"{where}: email CTA contains emoji — none in CTA (Emoji Violation)",
                         src="knowledge/channels/email.md rule 7")
                if UNSAFE_HTML.search(content):
                    fail(f"{where}: '{r.group(1)}' contains HTML/script markup — never allowed in copy")
                if step_channel == "sms" and SHORTENER.search(content):
                    fail(f"{where}: SMS uses a generic link shortener ({SHORTENER.search(content).group(1)}) — "
                         f"use the brand's own domain (Shortener Violation)", src="knowledge/channels/sms.md")
            if step_channel == "sms" and not service and vrows and not any(SMS_OPTOUT.search(r.group(2)) for r in vrows):
                fail(f"{path}:{line_no + block[:vm.start()].count(chr(10))}: SMS variant has no opt-out instruction "
                     f"(Missing Opt-out Violation)", src="knowledge/channels/sms.md")
        fb_body = block[fb.end():] if fb else ""
        fb_rows = [m for m in map(ROW.match, fb_body.splitlines()) if m]
        if step_channel == "sms" and not service and fb_rows and not any(SMS_OPTOUT.search(m.group(2)) for m in fb_rows):
            fail(f"{path}:{line_no + block[:fb.start()].count(chr(10))}: SMS fallback has no opt-out instruction "
                 f"(Missing Opt-out Violation)", src="knowledge/channels/sms.md")
        for vm in variants:
            v_line = line_no + block[: vm.start()].count("\n")
            after = block[vm.end():]
            fence = VARIANT_JSON_FENCE.match(after.lstrip("\n"))
            if not fence:
                fail(f"{path}:{v_line}: variant has no ```json strategy/hypothesis fence — Missing Variant Metadata Violation",
                     src="templates/copy-output.md § variant strategy/hypothesis JSON")
                continue
            try:
                meta = json.loads(fence.group(1))
            except json.JSONDecodeError as e:
                fail(f"{path}:{v_line}: variant metadata is not valid JSON: {e} — Missing Variant Metadata Violation",
                     src="templates/copy-output.md § variant strategy/hypothesis JSON")
                continue
            for key in ("strategy", "hypothesis"):
                if not str(meta.get(key, "")).strip():
                    fail(f"{path}:{v_line}: variant metadata missing non-empty '{key}' — Missing Variant Metadata Violation",
                         src="templates/copy-output.md § variant strategy/hypothesis JSON")

    # Legal-review flag without its required explanation is worse than no
    # flag: it tells the reader "something needs sign-off" without saying
    # what, so nobody can act on it. "Review status" is a whole-document
    # header field (before any "## Step" split), not per-step — checked once
    # here, against the full text, not inside the per-step loop above.
    # "Reviewer notes" itself is written per-step (right after that step's
    # Fallback), so at least one non-placeholder instance must exist anywhere
    # in the document when the document-level flag is ⚖️.
    review_m = REVIEW_STATUS_RE.search(text)
    if review_m and "⚖" in review_m.group(1):
        has_real_notes = any(
            m.group(1).strip() and not m.group(1).strip().startswith("<")
            for m in REVIEWER_NOTES_RE.finditer(text)
        )
        if not has_real_notes:
            fail(
                f"{path}: Review status is ⚖️ legal review required but no 'Reviewer notes' "
                f"with actual content was found — the exact claim and triggering rule must be "
                f"stated (Missing Legal Notes Violation)",
                src="templates/copy-output.md § Review status / Reviewer notes",
            )

    in_code = False
    rows = 0
    channel = None
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        head = STEP_HEAD.match(line)
        if head:
            channel = channel_of_heading(line)
            if channel is None:
                warn(f"{path}:{i}: step heading names no known channel "
                     f"({', '.join(sorted(CHANNELS))}) — canonical ceilings "
                     f"can't be checked for this step's rows",
                     src="templates/copy-output.md § step heading contract")
            continue
        m = ROW.match(line)
        if not m and channel is not None and TABLE_ROW.match(line) and not re.match(r"^\|\s*-", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and tr_fold(cells[0]) not in ("field", "alan") and len(cells) >= 3:
                fail(f"{path}:{i}: copy row not parseable (expected | Field | Content | Chars | Limit |, numbers in the "
                     f"last two cells): {line.strip()[:80]} — the row's counts, ceilings and banned words were not checked",
                     src="templates/copy-output.md § table rules")
        if m:
            field, content, declared, limit = m.group(1), m.group(2), int(m.group(3)), int(m.group(5))
            minimum = int(m.group(4)) if m.group(4) else None
            if field.lower() in ("field", "alan"):
                continue
            rows += 1
            content = re.sub(r"<br\s*/?>", "", content).replace("\\|", "|")  # count what the recipient reads
            actual = len(content)
            # 5a. declared count must be the truth, not an estimate
            if actual != declared:
                fail(
                    f"{path}:{i}: '{field}' declared {declared} chars but content is "
                    f"{actual} — counts must be real (Count Integrity Violation)",
                    src="templates/copy-output.md § chars table (Declared = actual count)",
                )
            # 5b. limit — declared, then canonical (inflated Limit columns don't help)
            if actual > limit:
                fail(f"{path}:{i}: '{field}' is {actual} chars, limit {limit} — Limit Violation",
                     src=channel_rule_src(channel))
            fkey = field_key(field)
            canon_min = _channel_mins.get(channel or "", {}).get(fkey) if channel else None
            load_channel_limits()
            canon_min = _channel_mins.get(channel or "", {}).get(fkey) if channel else None
            floor = max(x for x in (minimum, canon_min, 0) if x is not None)
            if floor and actual < floor and "{{" not in content:
                fail(f"{path}:{i}: '{field}' is {actual} chars, under the minimum {floor} — Length Violation",
                     src=channel_rule_src(channel))
            canon = canonical_limit(field, channel, content)
            if canon is not None and channel == "sms" and fkey == "body":
                enc, units = sms_units(content)
                if units != actual and units > canon:
                    fail(f"{path}:{i}: SMS body is {units} {enc} units (extension characters count 2, "
                         f"UCS-2 counts UTF-16 units), over the single-segment ceiling {canon}",
                         src=channel_rule_src(channel))
            if canon is not None:
                if limit > canon:
                    fail(
                        f"{path}:{i}: '{field}' declares limit {limit} but the channel "
                        f"ceiling is {canon} — Limit Inflation Violation",
                        src=channel_rule_src(channel),
                    )
                if actual > canon:
                    fail(
                        f"{path}:{i}: '{field}' is {actual} chars, channel ceiling "
                        f"{canon} — Limit Violation",
                        src=channel_rule_src(channel),
                    )
            elif channel is not None and channel in load_channel_limits() and fkey not in NO_CEILING:
                warn(f"{path}:{i}: '{field}' is not a field of {channel}, so its length was not checked against the "
                     f"channel ceiling; use the names in templates/copy-output.md")
            elif channel is None:
                warn(f"{path}:{i}: '{field}' has no detected channel (no preceding '## Step ... — <channel>' "
                     f"header) — channel-ceiling backstop skipped for this row")
            # 5c. em/en dash in customer-facing copy
            if EMDASH.search(content):
                fail(f"{path}:{i}: '{field}' contains em/en dash — banned in customer copy",
                     src="agents/copy-writer.md § Mechanics (commas, periods, parentheses instead)")
            # 5e. candidate banned/spam terms (quoted literals only — see banned_terms_for).
            # A hit is a CANDIDATE, not a certain violation: it can over-match a term that's
            # a substring of an unrelated longer word, or one appearing inside a required
            # legal disclaimer — warn, don't fail, so the reviewer confirms context instead
            # of a false positive blocking the pipeline outright.
            folded_content = _banned_match_fold(content)
            for term in banned_terms_for(sector, channel):
                # from a word start: "filtre: orta" is not the "re: " of a fake reply
                if term and re.search((r"(?<!\w)" if term[0].isalnum() else "") + re.escape(term), folded_content):
                    warn(f"{path}:{i}: '{field}' contains candidate banned term '{term}' — "
                         f"confirm in context, not an automatic violation (Banned Word Candidate)",
                         src=f"knowledge/lexicons/{sector}.md § banned list" if sector
                             else "knowledge/lexicons/<sector>.md § banned list")
        # 5d. discount ceiling anywhere in copy text (outside code fences).
        # The %NN figure must sit NEAR a discount word (±40 chars) — a line like
        # "İndirim: yok ... push izinli oran %40" mentions a percentage that is
        # not a discount, and line-level matching flagged exactly that in a live run.
        if max_discount is not None and not in_code:
            for val in _word_discounts(line):
                if val > max_discount:
                    fail(f"{path}:{i}: offers about %{val:g} off ({line.strip()[:60]}), brand limit is %{max_discount:g} "
                         f"— Discount Limit Violation", src="brand config incentive_policy / --max-discount")
        if max_discount is not None:
            for val, certain in percent_offers(line):
                if val <= max_discount:
                    continue
                if certain:
                    fail(f"{path}:{i}: mentions %{val:g} discount, brand limit is %{max_discount:g} "
                         f"— Discount Limit Violation",
                         src="brand config incentive_policy (output/brands/<brand>.md) / --max-discount")
                elif ROW.match(line):
                    warn(f"{path}:{i}: %{val:g} is above the brand's %{max_discount:g} limit; confirm it is not a price cut")
    if rows:
        ok(f"{rows} copy table rows recounted")
    else:
        fail(f"{path}: no copy rows could be parsed — nothing in this doc was checked")


# --------------------------------------------------------- consistency
# templates/journey-doc.md (human-reviewed) and the journey JSON (what
# lifecycle-export actually consumes) are two independent representations of
# the same design — nothing previously checked they agree. Deliberately
# narrow: only compare what's reliably parseable without false positives.
# Never diff intent text (wording legitimately varies between drafts) or
# wait-duration equivalence (markdown's natural-language phrasing vs the
# JSON's strict ISO 8601 can't be normalized against each other safely) —
# those stay a human read. Step count, channel-per-step, branch-condition
# PRESENCE (not content), KPI count/types, id, and depth_class are all
# closed-vocabulary or structural facts a regex can compare without guessing.
MD_ID_RE = re.compile(r"\*\*ID:\*\*\s*`([^`]+)`")
MD_DEPTH_RE = re.compile(r"\*\*Depth class:\*\*\s*(simple|standard|branched)\b", re.I)
MD_STEP_ROW = re.compile(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$", re.M)
MD_KPI_ROW = re.compile(r"^\|([^|]+)\|\s*(primary|secondary|guardrail)\s*\|([^|]*)\|([^|]*)\|\s*$", re.M | re.I)
EMPTY_CELL = ("", "—", "-")


def _md_section(text, heading_re):
    m = heading_re.search(text)
    if not m:
        return ""
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def _journey_render():
    """Import scripts/journey_render.py (same dir) — the single source of truth
    for the generated §5 table and §8 Mermaid, so this check compares the doc
    against exactly what the pipeline emits, never a second hand-authored copy."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import journey_render  # noqa: PLC0415

    return journey_render


def check_consistency(md_path, json_path):
    print(f"== consistency: {md_path} vs {json_path}")
    try:
        md = open(md_path, encoding="utf-8").read()
    except Exception as e:  # noqa: BLE001
        fail(f"{md_path}: unreadable: {e}")
        return
    try:
        with open(json_path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception as e:  # noqa: BLE001
        fail(f"{json_path}: invalid JSON: {e}")
        return

    before = len(failures)

    m = MD_ID_RE.search(md)
    if not m:
        warn(f"{md_path}: no '**ID:** `...`' header found — skipping id check")
    elif m.group(1) != doc.get("id"):
        fail(f"{md_path}: id '{m.group(1)}' != {json_path}: id '{doc.get('id')}'")

    m = MD_DEPTH_RE.search(md)
    if m:
        md_depth = m.group(1).lower()
        if "depth_class" in doc:
            if md_depth != doc["depth_class"]:
                fail(f"{md_path}: depth class '{md_depth}' != {json_path}: depth_class '{doc['depth_class']}'")
        else:
            warn(f"{json_path}: markdown declares depth class '{md_depth}' but JSON has no depth_class field")

    if doc.get("flow") or jg.is_v2(doc):
        # Explicit-branch-tree journeys (and every schema-2.0 node graph): the §5 step table and §8 Mermaid are
        # GENERATED, not hand-authored. Regenerate both from the JSON and require
        # the doc to reproduce them exactly. The exact §5 match subsumes the old
        # per-row channel + branch-presence checks (they are just columns of that
        # table) and is strictly stronger; the §8 match is a check the hand-authored
        # path never had at all.
        jr = _journey_render()
        if jr._norm(jr.extract_step_table(md)) != jr._norm(jr.render_step_table(doc)):
            fail(
                f"{md_path}: §5 step table does not match scripts/journey_render.py output for {json_path} "
                f"— it is generated from the JSON's steps, not hand-edited; regenerate with "
                f"`python3 scripts/journey_render.py {json_path} --section table`"
            )
        if jr._norm(jr.extract_mermaid(md)) != jr._norm(jr.render_mermaid(doc)):
            fail(
                f"{md_path}: §8 Mermaid diagram does not match scripts/journey_render.py output for {json_path} "
                f"— it is generated from the JSON's flow, not hand-edited; regenerate with "
                f"`python3 scripts/journey_render.py {json_path} --section mermaid`"
            )
    else:
        steps_section = _md_section(md, re.compile(r"^## 5\. Steps", re.M))
        md_steps = []
        for row in MD_STEP_ROW.finditer(steps_section):
            idx, _wait, channel, _intent, branch, _copyref = (g.strip() for g in row.groups())
            if not idx.isdigit():
                continue  # header row ("#") or separator ("---") — not a data row
            md_steps.append({"channel": channel.strip("` "), "has_branch": branch not in EMPTY_CELL})
        json_steps = doc.get("steps", [])
        if md_steps:
            if len(md_steps) != len(json_steps):
                fail(f"{md_path}: {len(md_steps)} step rows vs {json_path}: {len(json_steps)} steps — count mismatch")
            else:
                for i, (ms, js) in enumerate(zip(md_steps, json_steps), 1):
                    if ms["channel"] and ms["channel"] != js.get("channel"):
                        fail(f"{md_path} step {i}: channel '{ms['channel']}' != {json_path} step {i}: channel '{js.get('channel')}'")
                    js_has_branch = bool(js.get("branch_condition"))
                    if ms["has_branch"] != js_has_branch:
                        fail(
                            f"{md_path} step {i}: branch-condition presence ({ms['has_branch']}) != "
                            f"{json_path} step {i}: ({js_has_branch})"
                        )
        else:
            warn(f"{md_path}: no parseable rows in section 5 (Steps) — skipping step comparison")

    kpi_section = _md_section(md, re.compile(r"^## 6\. Measurement", re.M))
    md_kpis = [
        (name.strip().strip("`"), ktype.lower())
        for name, ktype, _def, _target in MD_KPI_ROW.findall(kpi_section)
    ]
    json_kpis = [(k.get("name"), k.get("type")) for k in doc.get("kpis", [])]
    if md_kpis:
        if len(md_kpis) != len(json_kpis):
            fail(f"{md_path}: {len(md_kpis)} KPI rows vs {json_path}: {len(json_kpis)} kpis — count mismatch")
        md_types, json_types = sorted(t for _, t in md_kpis), sorted(t for _, t in json_kpis)
        if md_types != json_types:
            fail(f"{md_path}: KPI types {md_types} != {json_path}: KPI types {json_types}")
    else:
        warn(f"{md_path}: no parseable rows in section 6 (Measurement) — skipping KPI comparison")

    if len(failures) == before:
        if doc.get("flow"):
            ok("markdown/JSON agree on id, depth_class, KPI count+types; §5 table and §8 diagram match journey_render.py output")
        else:
            ok("markdown/JSON agree on id, depth_class, step count+channels+branch-presence, KPI count+types")


# -------------------------------------------------------------- portfolio
def check_portfolio(path):
    """portfolio.json: machine-readable journey registry.

    {"brand": str, "schema_version": "2.0"?, "caps": {...}?,
     "frequency_policy": {"window": "P7D", "on_breach": "defer|skip|priority"},   (2.0)
     "external_journeys_status": "declared|none_reported|unknown",                  (2.0)
     "external_journeys": [{"name","audience_groups":[...],"msgs":{ch:n}|null,"window":"P7D"}],
     "events_available": [...]?,
     "journeys": [{"id","file"?,"pattern","stage","priority","channels",
                   "audience_group","est_msgs_per_week": {ch: n},"vertical"?}],
     "audience_overlaps": [[g1, g2], ...], "campaign_msgs_per_week": {ch: n}?}

    Frequency is computed from each journey file's actual sends (worst path,
    rolling 7-day window). est_msgs_per_week is a declaration to check, never
    the source of truth: a declaration below the computed load fails.
    Group and overlap sums assume entries can coincide (conservative)."""
    print(f"== portfolio: {path}")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception as e:  # noqa: BLE001
        fail(f"{path}: invalid JSON: {e}")
        return

    js = doc.get("journeys", [])
    if not isinstance(js, list) or not js:
        fail(f"{path}: no journeys in registry")
        return
    v2p = doc.get("schema_version") == "2.0"
    if v2p:
        with open(os.path.join(os.path.dirname(schema_path()), "portfolio.schema.json"), encoding="utf-8") as f:
            perrs = jsl.iter_errors(json.load(f), doc)
        for e in perrs[:8]:
            fail(f"{path}: schema: {'/'.join(map(str, e.path))}: {e.message}", src="templates/portfolio.schema.json")
        if perrs:
            print("  (registry checks skipped until the schema errors above are fixed)")
            return
    if doc.get("scope") == "single":
        unverifiable(f"{path}: single-journey run: other journeys' eligibility and portfolio coverage were not "
                     f"reviewed (frequency is still checked against declared existing journeys)", critical=False)
    base_dir = os.path.dirname(os.path.abspath(path))
    inventory = doc.get("events_available")

    ids = [j.get("id") for j in js]
    for dup in {i for i in ids if ids.count(i) > 1}:
        fail(f"{path}: duplicate journey id '{dup}'")
    consented = doc.get("allowed_channels")
    if isinstance(consented, list):
        for j in js:
            off = sorted(set(j.get("channels") or []) - set(consented))
            if off:
                fail(f"{path}: journey '{j.get('id')}' sends on {off}, which the brand can't send on or users haven't "
                     f"consented to (allowed_channels {sorted(consented)}) — Channel Consent Violation")
    elif v2p:
        unverifiable(f"{path}: no allowed_channels in the registry: the brand's consented channels were not checked "
                     f"across the portfolio", critical=False)

    verticals_present = [j.get("vertical") for j in js if j.get("vertical")]
    if verticals_present and len(verticals_present) < len(js):
        missing = [j.get("id") for j in js if not j.get("vertical")]
        warn(f"{path}: {len(verticals_present)}/{len(js)} journeys declare 'vertical' — mixed declaration "
             f"usually means an oversight. Missing on: {missing}")

    policy = doc.get("frequency_policy") or {}
    if v2p:
        if policy.get("on_breach") not in ("defer", "skip", "priority"):
            fail(f"{path}: frequency_policy.on_breach must say what happens at a cap breach: defer | skip | priority")
        if policy.get("window", "P7D") != "P7D":
            unverifiable(f"{path}: frequency window {policy.get('window')} — caps are defined per rolling 7 days; "
                         f"other windows are not computed")

    defaults = load_default_caps()
    caps = dict(defaults)
    for ch, v in (doc.get("caps") or {}).items() if isinstance(doc.get("caps"), dict) else []:
        if not isinstance(v, (int, float)) or v < 0:
            fail(f"{path}: caps.{ch} must be a non-negative number, got {v!r}")
        elif ch in defaults and v > defaults[ch]:
            fail(f"{path}: caps.{ch} = {v} loosens the compliance default {defaults[ch]}; a registry may only "
                 f"tighten caps (CLAUDE.md rule 8)")
        else:
            caps[ch] = min(v, defaults.get(ch, v))
    loads, analyses = {}, {}
    for j in js:
        jid = j.get("id")
        declared = j.get("est_msgs_per_week")
        if declared is not None and not isinstance(declared, dict):
            fail(f"{path}: journey '{jid}': est_msgs_per_week must be a per-channel dict like "
                 f"{{\"email\": 2, \"push\": 1}}, got {type(declared).__name__} ({declared!r})")
            declared = None
        computed, legacy, cls = None, False, "marketing"
        f = j.get("file")
        if f:
            fp = f if os.path.isabs(f) else os.path.join(base_dir, f)
            if not os.path.isfile(fp):
                fail(f"{path}: journey '{jid}': file '{f}' not found")
            else:
                try:
                    jd = json.load(open(fp, encoding="utf-8"))
                except Exception as e:  # noqa: BLE001
                    jd = None
                    fail(f"{path}: journey '{jid}': file '{f}' is not valid JSON ({e})")
                if isinstance(jd, dict):
                    sends = {n.get("channel") for n in jd.get("nodes") or [] if n.get("kind") == "message"}
                    for key, got, want in (("id", jid, jd.get("id")), ("pattern", j.get("pattern"), jd.get("pattern"))):
                        if got and want and got != want:
                            fail(f"{path}: journey '{jid}': {key} is '{got}' in the registry but '{want}' in {f}")
                    if jg.is_v2(jd) and j.get("channels") and not sends <= set(j["channels"]):
                        fail(f"{path}: journey '{jid}': sends on {sorted(sends - set(j['channels']))}, which the registry "
                             f"row doesn't list")
                if jd is not None and jg.is_v2(jd):
                    cls = jd.get("journey_class", "marketing")
                    res = check_journey_v2(fp, jd, "", inventory=inventory, report=False)
                    analyses[jid] = (jd, res)
                    for lvl, msg, crit in res["findings"].items:
                        if lvl == "error":
                            fail(f"{path}: journey '{jid}' ({f}): {msg}")
                        elif lvl == "unverifiable" and crit:
                            unverifiable(f"{path}: journey '{jid}' ({f}): {msg}")
                    if res["structure_ok"]:
                        computed = {k: v for k, v in res["freq"].items() if k != "total"}
                        if res["freq_has_unknown"]:
                            unverifiable(f"{path}: journey '{jid}': some send times are not computable; its load "
                                         f"is a conservative upper bound")
                    else:
                        fail(f"{path}: journey '{jid}': graph is broken; run `validate_output.py journey {f}`")
                elif jd is not None:
                    computed, legacy = jg.legacy_frequency(jd)[0], True
                    unverifiable(f"{path}: journey '{jid}' is legacy 1.x: only a lower bound of its weekly load "
                                 f"can be computed (unconditioned steps, both readings of its waits)")
        elif v2p:
            fail(f"{path}: journey '{jid}' has no 'file': frequency must be computed from the journey's sends")
        # service/transactional journeys still contribute their marketing-purpose sends
        # (journey_graph counts only those), so an upsell inside a renewal notice is capped
        if computed is not None:
            if isinstance(declared, dict):
                for ch, v in sorted(computed.items()):
                    d = declared.get(ch, 0)
                    if d < v:
                        fail(f"{path}: journey '{jid}': declares {d} {ch} message(s) per week, but {'at least ' if legacy else ''}"
                             f"computed {v} from its sends inside a rolling 7-day window — the declaration is not "
                             f"a verification source")
            loads[jid] = (j.get("audience_group", "all"), computed)
        else:
            if not v2p:
                unverifiable(f"{path}: journey '{jid}': frequency taken from its own declaration (no journey file), "
                             f"not computed from sends")
            if isinstance(declared, dict):
                loads[jid] = (j.get("audience_group", "all"), declared)

    groups = {}
    for jid, (g, load) in loads.items():
        groups.setdefault(g, {"_journeys": []})["_journeys"].append(jid)
        for ch, n in load.items():
            groups[g][ch] = groups[g].get(ch, 0) + n

    status = doc.get("external_journeys_status")
    known_groups = {g for g, _ in loads.values()}
    if status == "declared" and not (doc.get("external_journeys") or []):
        unverifiable(f"{path}: external_journeys_status is 'declared' but no existing journey is listed; global "
                     f"frequency is not verified")
    if status == "declared":
        for e in doc.get("external_journeys") or []:
            if not isinstance(e, dict):
                fail(f"{path}: external_journeys entries must be objects, got {e!r}")
                continue
            name = e.get("name", "?")
            msgs = e.get("msgs")
            if not isinstance(msgs, dict):
                unverifiable(f"{path}: existing journey '{name}' has no message counts; global frequency not verified")
                continue
            bad = {k: v for k, v in msgs.items() if k not in CHANNELS or not isinstance(v, int) or v < 0}
            if bad:
                fail(f"{path}: existing journey '{name}' msgs {bad}: keys must be channels {sorted(CHANNELS)} and "
                     f"values whole numbers ≥ 0")
                msgs = {k: v for k, v in msgs.items() if k not in bad}
            known_groups |= set(e.get("audience_groups") or ["all"])
            if e.get("window", "P7D") != "P7D":
                unverifiable(f"{path}: existing journey '{name}' counted per {e.get('window')}, not per 7 days")
                continue
            for g in e.get("audience_groups") or ["all"]:
                grp = groups.setdefault(g, {"_journeys": []})
                grp["_journeys"].append(f"existing:{name}")
                for ch, n in msgs.items():
                    grp[ch] = grp.get(ch, 0) + n
    elif status == "none_reported":
        ok("user reported no existing journeys outside this portfolio")
    else:
        unverifiable(f"{path}: existing journeys outside this portfolio are unknown — frequency is verified "
                     f"within this portfolio only, NOT globally")

    breach_note = f" · on breach: {policy['on_breach']}" if policy.get("on_breach") else ""

    def check_caps(label, sums):
        total = sum(v for k, v in sums.items() if k != "_journeys")
        for ch, n in sums.items():
            if ch == "_journeys":
                continue
            if n > caps.get(ch, 99):
                fail(f"{path}: {label}: worst case {n} {ch}-msgs per rolling 7 days exceeds cap {caps[ch]} "
                     f"(journeys: {sums['_journeys']}) — Frequency Cap Violation{breach_note}",
                     src="knowledge/compliance/consent-and-quiet-hours.md § Default frequency caps")
        if total > caps["total"]:
            fail(f"{path}: {label}: worst case {total} msgs per rolling 7 days total exceeds cap {caps['total']} "
                 f"— Frequency Cap Violation{breach_note}",
                 src="knowledge/compliance/consent-and-quiet-hours.md § Default frequency caps")

    if "all" in groups and len(groups) > 1:
        # a journey or existing series for "all" reaches every member of every other group
        base = groups.pop("all")
    else:
        base = {}

    def with_base(sums):  # once per person, however many groups that person is in
        out = dict(sums)
        for ch, n in base.items():
            out[ch] = (out.get(ch, 0) + n) if ch != "_journeys" else out.get("_journeys", []) + n
        return out

    for g, sums in groups.items():
        check_caps(f"audience group '{g}'", with_base(sums))
    overlaps = doc.get("audience_overlaps") or []
    if not isinstance(overlaps, list) or any(not isinstance(c, list) or len(c) < 2 for c in overlaps):
        fail(f"{path}: audience_overlaps must be a list of group lists, each naming ≥ 2 groups "
             f"(e.g. [[\"new_signups\", \"cart_abandoners\"]]), got {overlaps!r}")
        overlaps = [c for c in overlaps if isinstance(c, list) and len(c) >= 2] if isinstance(overlaps, list) else []
    for combo in overlaps:
        unknown = [g for g in combo if g not in groups and g not in known_groups]
        if unknown:
            fail(f"{path}: audience_overlaps names unknown group(s) {unknown}; groups are {sorted(groups)}")
    if len(groups) > 1 and doc.get("audience_overlaps") == []:
        warn(f"{path}: audience_overlaps is empty: {len(groups)} groups are taken as never sharing a person, so their "
             f"loads are not added up; confirm that is true")
    if len(groups) > 1 and not overlaps and "audience_overlaps" not in doc:
        # nothing says these audiences are disjoint (an explicit [] does): assume one person can be in all of them (conservative)
        unverifiable(f"{path}: {len(groups)} audience groups and no audience_overlaps: assuming they can all coincide "
                     f"for one person; declare the real overlaps (or that groups are disjoint) to narrow this",
                     critical=False)
        overlaps = [sorted(groups)]
    overlap_sums = {}
    for combo in overlaps:
        merged = {"_journeys": []}
        for g in combo:
            for ch, n in groups.get(g, {}).items():
                merged[ch] = (merged.get(ch, 0) + n) if ch != "_journeys" else merged["_journeys"] + n
        merged = with_base(merged)
        overlap_sums["+".join(combo)] = merged
        check_caps(f"overlap {'+'.join(combo)}", merged)
    camp = doc.get("campaign_msgs_per_week") or {}
    if camp and not isinstance(camp, dict):
        fail(f"{path}: campaign_msgs_per_week must be a per-channel dict, got {type(camp).__name__}")
        camp = {}
    if camp:
        for label, sums in [(f"audience group '{g}'", with_base(s)) for g, s in groups.items()] + \
                           [(f"overlap {k}", s) for k, s in overlap_sums.items()]:
            merged = dict(sums)
            for ch, n in camp.items():
                merged[ch] = merged.get(ch, 0) + n
            check_caps(f"campaign week — {label}", merged)

    # handoffs between journeys: target exists, no uncontrolled return loops
    edges = {}
    for jid, (jd, res) in analyses.items():
        for n in res["by_id"].values():
            h = n.get("handoff") if n.get("kind") == "exit" else None
            if h and h.get("to"):
                if h["to"] not in ids:
                    fail(f"{path}: journey '{jid}' hands off to '{h['to']}', which is not in this portfolio")
                edges.setdefault(jid, set()).add(h["to"])

    def cyc(u, trail):
        for v in edges.get(u, ()):
            if v in trail:
                return trail[trail.index(v):] + [v]
            r = cyc(v, trail + [v])
            if r:
                return r
        return None

    seen_cycles = set()
    for s in edges:
        c = cyc(s, [s])
        if c and frozenset(c) not in seen_cycles:
            seen_cycles.add(frozenset(c))
            uncooled = [x for x in c[:-1] if (analyses.get(x, ({}, None))[0].get("reentry") or {}).get("policy") != "after_cooldown"]
            if uncooled:
                fail(f"{path}: handoff loop {' -> '.join(c)} with no cooldown on {uncooled}: a user can bounce "
                     f"between these journeys indefinitely")
    ok(f"{len(js)} journeys, {len(groups)} audience groups, {len(overlaps)} overlap combos checked against caps "
       f"(computed from sends where a journey file is given)")


# ---------------------------------------------------------------- canvas
def _canvas_skeleton(text):
    """Neutralize the swappable regions (JOURNEYS array, HOLDOUT_TIP/DATA_NOTE
    constants, <title>, eyebrow/h1/lede) — everything else must match the
    template byte-for-byte (CLAUDE.md rule 2's copy-then-edit mechanism)."""
    out, in_j, in_ui = [], False, False
    for ln in text.splitlines():
        s = ln.strip()
        if in_j:
            if s == "];":
                in_j = False
                out.append("@JOURNEYS@")
            continue
        if in_ui:
            if ln.startswith("};"):
                in_ui = False
                out.append("@UI@")
            continue
        if s.startswith("const JOURNEYS"):
            in_j = True
            continue
        if ln.startswith("const UI = {"):
            in_ui = True  # interface words: swapped per output language (templates/ui-en.json)
            continue
        ln = re.sub(r'<html lang="[a-z-]+"', '<html lang="@"', ln)
        if s.startswith("const HOLDOUT_TIP") or s.startswith("const DATA_NOTE"):
            out.append("@CONST@")
            continue
        ln = re.sub(r"<title>.*?</title>", "<title>@</title>", ln)
        ln = re.sub(r'(<p class="eyebrow">).*?(</p>)', r"\1@\2", ln)
        ln = re.sub(r"(<h1>).*?(</h1>)", r"\1@\2", ln)
        ln = re.sub(r'(<p class="lede">).*?(</p>)', r"\1@\2", ln)
        out.append(ln)
    return out


def check_canvas(path, template):
    print(f"== canvas: {path} (template: {template})")
    try:
        out_sk = _canvas_skeleton(open(path, encoding="utf-8").read())
        tpl_sk = _canvas_skeleton(open(template, encoding="utf-8").read())
    except Exception as e:  # noqa: BLE001
        fail(f"{path}: unreadable: {e}")
        return
    text = open(path, encoding="utf-8").read()
    m = re.search(r"const JOURNEYS\s*=\s*(\[.*?\n\]);", text, re.S)
    body = m.group(1) if m else ""
    if not m or not re.search(r"\{", body):
        fail(f"{path}: JOURNEYS is empty — a canvas with no journeys is not a deliverable")
        return
    if not re.search(r"""["']?\b(kind|steps)\b["']?\s*:""", body):
        fail(f"{path}: JOURNEYS has no nodes or steps — the canvas would render blank")
        return
    if out_sk == tpl_sk:
        ok("canvas skeleton matches the template outside swappable regions")
        return
    diffs = [i for i, (a, b) in enumerate(zip(tpl_sk, out_sk)) if a != b]
    detail = f"first differing line ~{diffs[0] + 1}" if diffs else \
        f"line count differs (template {len(tpl_sk)}, output {len(out_sk)})"
    fail(
        f"{path}: canvas boilerplate drifted from {template} — {detail}. "
        f"The template is copied and edited in place, never retyped/elided; "
        f"only JOURNEYS, title, and header texts may change (keep header texts single-line)."
    )


# ------------------------------------------------------- copy vs copy canvas
def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def check_copy_canvas(md_path, canvas_json_path):
    """The reviewed markdown is the source of truth. The canvas object must show, step by
    step and variant by variant, exactly the fields scripts/copy_canvas.py derives from it
    (same order, same texts, same counts, the doc's own review status). Build the object
    with copy_canvas.py and this always holds; a hand-written one fails on any drift."""
    print(f"== copy canvas: {canvas_json_path} vs {md_path}")
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import copy_canvas  # noqa: PLC0415
        expected = copy_canvas.derive(md_path)
    except Exception as e:  # noqa: BLE001
        fail(f"{md_path}: unreadable copy doc ({type(e).__name__}: {e})")
        return
    try:
        data = json.load(open(canvas_json_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        fail(f"{canvas_json_path}: invalid JSON ({e})")
        return
    journeys = data if isinstance(data, list) else [data]
    got = next((j for j in journeys if isinstance(j, dict) and j.get("id") == expected["id"]), None)
    if got is None:
        fail(f"{canvas_json_path}: no journey with id '{expected['id']}' (the copy doc's id)")
        return
    def norm(s):
        return re.sub(r"<code class=\"variable\">(\{\{[^}]+\}\})</code>", r"\1", str(s)).strip()
    problems = 0
    es, gs = expected["steps"], got.get("steps") or []
    if len(es) != len(gs):
        fail(f"{canvas_json_path}: {len(gs)} step(s) on the canvas, {len(es)} in the reviewed doc")
        problems += 1
    for n, (e_s, g_s) in enumerate(zip(es, gs), 1):
        if g_s.get("review") not in (e_s["review"], "fix" if e_s["review"] == "notes" else None):
            fail(f"{canvas_json_path}: step {n} shows review '{g_s.get('review')}', the doc says '{e_s['review']}'")
            problems += 1
        ev, gv = e_s["variants"], g_s.get("variants") or []
        if len(ev) != len(gv):
            fail(f"{canvas_json_path}: step {n} has {len(gv)} variant(s) on the canvas, {len(ev)} in the doc")
            problems += 1
            continue
        for k, (e_v, g_v) in enumerate(zip(ev, gv)):
            ef = [(f[0], norm(f[1]), f[2]) for f in e_v["fields"]]
            gf = [(f[0], norm(f[1]), str(f[2]) if len(f) > 2 else "") for f in (g_v.get("fields") or [])
                  if isinstance(f, (list, tuple)) and len(f) >= 2]
            if ef != gf:
                diff = next(((a, b) for a, b in zip(ef, gf) if a != b), (ef[len(gf):len(gf) + 1] or [None])[0:1] + [None])
                fail(f"{canvas_json_path}: step {n} variant {chr(65 + k)} differs from the reviewed doc "
                     f"(first difference: doc {diff[0]!r} vs canvas {diff[1]!r})")
                problems += 1
            for f in g_v.get("fields") or []:
                if isinstance(f, (list, tuple)) and len(f) >= 2 and UNSAFE_HTML.search(str(f[1])):
                    fail(f"{canvas_json_path}: step {n} carries HTML/script markup in a field")
                    problems += 1
    if not problems:
        ok(f"{sum(len(v['fields']) for s in es for v in s['variants'])} reviewed fields match the canvas object")


# --------------------------------------------------------- dossier / audience
DQS_LINE_RE = re.compile(r"\*\*DQS:\*\*[^\n]*", re.I)
TIER_T3_RE = re.compile(r"\*\*Tier:\*\*\s*T3\b", re.I)
RELIABILITY_RE = re.compile(r"reliability:\s*(healthy|partial|degraded|unreliable|n/a)\b", re.I)
ACTIVATION_RE = re.compile(r"--\s*activation_status:\s*(ready|conditional)\b[ \t]*(.*)$", re.I | re.M)
AUDIENCE_HEAD_RE = re.compile(r"^--\s*journey:\s*(\S+)", re.M)


def check_dossier(path):
    """The score must be 0-100, and the DQS line must carry the Data Reliability Gate tag
    (docs/data-quality-score.md) — the same "a clean report is a claim, not a
    default" rule the activation/freshness/consistency tags follow. T3 has no
    pulled sample to check, so `reliability: n/a` is the only honest value there."""
    text = open(path, encoding="utf-8", errors="ignore").read()
    m = DQS_LINE_RE.search(text)
    if not m:
        fail(f"{path}: no **DQS:** line — the dossier header must state the score")
        return
    line = m.group(0)
    score = re.search(r"(\d+(?:\.\d+)?)\s*/\s*100", line)
    if score and float(score.group(1)) > 100:
        fail(f"{path}: DQS {score.group(1)}/100 is out of range; the score runs 0-100")
    rel = RELIABILITY_RE.search(line)
    if not rel:
        fail(f"{path}: DQS line has no reliability tag (healthy|degraded|unreliable, or n/a for T3): {line.strip()}")
        return
    is_t3 = bool(TIER_T3_RE.search(text))
    val = rel.group(1).lower()
    if is_t3 and val != "n/a":
        fail(f"{path}: T3 has no pulled data to check — reliability must be 'n/a', not '{val}'")
    elif not is_t3 and val == "n/a":
        fail(f"{path}: reliability 'n/a' is only valid for T3 — T1/T2 runs must report healthy|degraded|unreliable")
    else:
        ok(f"{path}: DQS line carries reliability: {val}")


def check_audiences(path):
    """Every audience carries an explicit activation_status (lifecycle-audience
    "Activation Preconditions"); `conditional` must say what to confirm."""
    if path.endswith(".json"):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            fail(f"{path}: not valid JSON ({e})")
            return
        items = data if isinstance(data, list) else data.get("audiences", []) if isinstance(data, dict) else []
        if not items:
            fail(f"{path}: no audiences found (expected a list, or {{'audiences': [...]}})")
            return
        for a in items:
            aid = a.get("journey", a.get("id", "?")) if isinstance(a, dict) else "?"
            st = a.get("activation_status") if isinstance(a, dict) else None
            if st not in ("ready", "conditional"):
                fail(f"{path}: audience {aid} activation_status must be ready|conditional, got {st!r}")
            elif st == "conditional" and not str(a.get("activation_note", "")).strip():
                fail(f"{path}: audience {aid} is conditional but has no activation_note saying what to confirm")
            else:
                ok(f"{path}: audience {aid} activation_status: {st}")
        return
    text = open(path, encoding="utf-8", errors="ignore").read()
    heads = list(AUDIENCE_HEAD_RE.finditer(text))
    if not heads:
        fail(f"{path}: no '-- journey: <id>' audience headers found")
        return
    for i, h in enumerate(heads):
        block = text[h.start(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        jid = h.group(1)
        if "-- validates:" not in block:
            fail(f"{path}: audience {jid} has no '-- validates:' decision-trace comment")
        act = ACTIVATION_RE.search(block)
        if not act:
            fail(f"{path}: audience {jid} has no '-- activation_status: ready|conditional' line")
        elif act.group(1).lower() == "conditional" and not act.group(2).strip():
            fail(f"{path}: audience {jid} is conditional but doesn't say what to confirm")
        else:
            ok(f"{path}: audience {jid} activation_status: {act.group(1).lower()}")


# ------------------------------------------------------------------ main
def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    global QUIET
    mode, rest = argv[0], argv[1:]
    if "--quiet" in rest:
        QUIET = True
        rest = [r for r in rest if r != "--quiet"]
    max_discount = None
    if "--max-discount" in rest:
        i = rest.index("--max-discount")
        try:
            max_discount = float(rest[i + 1])
        except (IndexError, ValueError):
            print("usage: --max-discount needs a number (the brand's maximum discount, in percent)", file=sys.stderr)
            return 2
        rest = rest[:i] + rest[i + 2 :]
    sector = None
    if "--sector" in rest:
        i = rest.index("--sector")
        if i + 1 >= len(rest) or rest[i + 1].startswith("--"):
            print("usage: --sector needs a sector slug", file=sys.stderr)
            return 2
        sector = rest[i + 1]
        rest = rest[:i] + rest[i + 2 :]
    for p in rest:
        if mode not in ("all",) and not p.startswith("--") and not os.path.exists(p):
            fail(f"{p}: file not found")

    if mode == "journey":
        show_timeline = "--timeline" in rest
        rest = [r for r in rest if r != "--timeline"]
        for p in rest:
            check_journey(p)
            if show_timeline:
                compact_timeline(p)
    elif mode == "copy":
        for p in rest:
            check_copy(p, max_discount, sector)
    elif mode == "portfolio":
        for p in rest:
            check_portfolio(p)
    elif mode == "consistency":
        if len(rest) != 2:
            print("usage: validate_output.py consistency <journey.md> <journey.json>")
            return 2
        check_consistency(rest[0], rest[1])
    elif mode == "copy-canvas":
        if len(rest) != 2:
            print("usage: validate_output.py copy-canvas <copy.md> <copy.canvas.json>")
            return 2
        check_copy_canvas(rest[0], rest[1])
    elif mode == "timeline":
        for p in rest:
            print_timeline(p)
    elif mode == "dossier":
        for p in rest:
            check_dossier(p)
    elif mode == "audience":
        for p in rest:
            check_audiences(p)
    elif mode == "canvas":
        template = None
        if "--template" in rest:
            i = rest.index("--template")
            template = rest[i + 1]
            rest = rest[:i] + rest[i + 2 :]
        if not template:
            print("usage: validate_output.py canvas <output.html> --template <template.html>")
            return 2
        for p in rest:
            check_canvas(p, template)
    elif mode == "all":
        root = rest[0]
        if not os.path.isdir(root):
            print(f"error: {root} is not a directory", file=sys.stderr)
            sys.exit(2)
        # First pass: collect every journey JSON's id -> path, so the second
        # pass can pair a journey-doc.md with its JSON without assuming a
        # filename convention (portfolio ordering, P0-first naming, etc. all
        # vary run to run — the id inside each file is the only stable key).
        journey_json_by_id = {}
        skip_dirs = {"runs", "exports", "_cache", "_bundle", "_audit5"}

        def walk(r):
            for dirpath, dirs, files in os.walk(r):
                dirs[:] = [d for d in dirs if d not in skip_dirs]  # archived runs are not this run's deliverables
                yield dirpath, dirs, files
        for dirpath, _dirs, files in walk(root):
            for fn in sorted(files):
                if not fn.endswith(".json") or fn == "portfolio.json":
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    with open(p, encoding="utf-8") as f:
                        peek = json.load(f)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(peek, dict) and ("steps" in peek or "nodes" in peek) and "id" in peek:
                    journey_json_by_id[peek["id"]] = p

        tpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates")
        for dirpath, _dirs, files in walk(root):
            for fn in sorted(files):
                p = os.path.join(dirpath, fn)
                if fn == "portfolio.json":
                    check_portfolio(p)
                elif fn == "dossier.md":
                    check_dossier(p)
                elif fn in ("audiences.sql", "audiences-traits.json"):
                    check_audiences(p)
                elif fn == "canvas.html":
                    check_canvas(p, os.path.join(tpl_dir, "canvas.html"))
                elif fn in ("iletisim-metinleri.html", "message-copy.html"):
                    check_canvas(p, os.path.join(tpl_dir, "copy-canvas.html"))
                elif fn.endswith(".json"):
                    # Shape-check before routing to the journey schema — an
                    # unrelated JSON artifact dropped in output/ (a DQS
                    # summary, a QA-payload export) isn't journey-shaped and
                    # would otherwise hard-fail against journey.schema.json's
                    # required fields for no real reason.
                    try:
                        with open(p, encoding="utf-8") as f:
                            peek = json.load(f)
                    except (OSError, ValueError) as e:
                        fail(f"{p}: invalid JSON: {e}")
                        continue
                    if isinstance(peek, dict) and ("steps" in peek or "nodes" in peek):
                        check_journey(p)
                    else:
                        warn(f"{p}: skipped in 'all' mode — not journey-shaped (no steps/kpis)")
                elif fn.endswith(".md"):
                    try:
                        text = open(p, encoding="utf-8", errors="ignore").read()
                    except Exception:  # noqa: BLE001
                        text = ""
                    # Detect a copy doc by its actual structure (the "## Step"
                    # markers every copy doc has, regardless of language),
                    # not by filename — TR output is named iletisim-metinleri
                    # (-kaynak).md, EN is copy-output-derived, neither always
                    # matches a fixed prefix/regex on the filename alone.
                    id_match = MD_ID_RE.search(text)
                    if id_match and re.search(r"^## 5\. Steps", text, re.M):
                        jid = id_match.group(1)
                        json_path = journey_json_by_id.get(jid)
                        if json_path:
                            check_consistency(p, json_path)
                        else:
                            warn(f"{p}: journey doc id '{jid}' has no matching journey JSON in {root} — "
                                 f"skipping consistency check (the JSON may not have been written yet)")
                    elif STEP_HEAD.search(text[:4096]) or re.search(r"^## Step\b", text[:4096], re.M):
                        check_copy(p, max_discount, sector)
    else:
        print(__doc__)
        return 2

    schema_ver = load_schema().get("x-schema-version", "?")
    crit = [m for m, c in unverifiable_items if c]
    print()
    print(f"validator {VALIDATOR_VERSION} · journey schema {schema_ver} · "
          f"{len(failures)} error(s) · {len(warnings)} warning(s) · {len(unverifiable_items)} unverifiable "
          f"({len(crit)} critical)")
    if failures:
        # A fixed, predictable block at the end — not a request to re-scan
        # interleaved FAIL/warn/ok lines above — is what makes this reliably
        # re-promptable, whether the reader is a human or the same agent one
        # turn later. This restates, never auto-fixes: CLAUDE.md rule 12 and
        # this file's own exit message both say "stop and report", and that's
        # not just caution for its own sake — LLM self-correction without an
        # external, ground-truth check has a documented tendency to degrade
        # rather than improve results, which is exactly why this validator
        # exists as that external check instead of trusting a model to catch
        # its own mistakes unaided.
        print(f"TO FIX ({len(failures)}):")
        for i, f in enumerate(failures, 1):
            print(f"  {i}. {f}")
        print()
        print(f"OUTPUT VALIDATION FAILED — {len(failures)} violation(s). "
              "Stop and report; do not self-correct compliance violations.")
        return 1
    if crit:
        print(f"UNVERIFIED ({len(crit)}):")
        for i, m in enumerate(crit, 1):
            print(f"  {i}. {m}")
        print()
        print(f"OUTPUT VALIDATION INCOMPLETE — no errors, but {len(crit)} critical item(s) could not be verified. "
              "Present the output only together with this list; do not report it as passed.")
        return 3
    print(f"OUTPUT VALIDATION PASSED ({len(warnings)} warning(s))")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001  a crash must read as a failure with a cause, never as a traceback
        print(f"FAIL: validator could not process the input: {type(e).__name__}: {e}")
        print("OUTPUT VALIDATION FAILED — 1 violation(s). Stop and report; do not self-correct compliance violations.")
        sys.exit(1)
