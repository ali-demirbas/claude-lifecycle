#!/usr/bin/env python3
"""0.4.3 regressions: each case failed on 0.4.2. Prints PASS/FAIL lines; exit 1 on any failure."""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SC = os.path.join(HERE, "..")
ROOT = os.path.normpath(os.path.join(SC, ".."))
sys.path.insert(0, SC)
import build_canvas as bc  # noqa: E402
import copy_canvas as cc  # noqa: E402
import eligibility as el  # noqa: E402
import journey_graph as jg  # noqa: E402
import validate_input as vi  # noqa: E402
import validate_output as vo  # noqa: E402

BAD = []
TMP = tempfile.mkdtemp()
JID = "ecom-abandoned-cart-01"
BASE = json.load(open(os.path.join(ROOT, "examples", "ecommerce-full-ga4", "05-journey-cart-recovery.json"), encoding="utf-8"))


def check(label, good):
    print(("PASS: " if good else "FAIL: ") + label)
    if not good:
        BAD.append(label)


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(SC, script), *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def write(rel, text):
    p = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False))
    return p


def doc(body, channel="email", field="Body", limit=None, fallback="Hello there.", extra="", name="c"):
    cap = limit or {"email": 350, "sms": 160, "push": 120}[channel]
    return write(f"{name}.md", f"""# Copy — T (`{JID}`)

**Review status:** ✅ passed copy-reviewer

## Step 1 — {channel} (`step-1`)

**Intent:** x · **Target tone:** y

### Variant A — single variant

```json
{{"strategy": "utility", "hypothesis": "h"}}
```

| Field | Content | Chars | Limit |
|---|---|---|---|
| {field} | {body} | {len(body.replace('<br>', ''))} | ≤ {cap} |

### Fallback (short)

| Field | Content | Chars | Limit |
|---|---|---|---|
| Body | {fallback} | {len(fallback)} | ≤ {cap} |
{extra}
""")


def copy_result(body, **kw):
    return run("validate_output.py", "copy", doc(body, **kw), "--max-discount", "10", "--sector", "ecommerce")


# --- eligibility: a brand that tracks its playbook's must-have events gets its P0 journeys
for fn in sorted(os.listdir(os.path.join(ROOT, "knowledge", "industries"))):
    if fn.startswith("_") or not fn.endswith(".md"):
        continue
    sector, text = fn[:-3], open(os.path.join(ROOT, "knowledge", "industries", fn), encoding="utf-8").read()
    must = re.findall(r"`([a-z_]+)`", re.search(r"^\*\*Must-have\*\*.*$", text, re.M).group(0))
    smap = {"tier": "T1", "sector": sector,
            "events": [{"name": e, "mapping": "mapped", "usable": True} for e in must],
            "attributes": [{"name": a, "available": True} for a in must + ["trial_length"]]}
    prio = el.priorities(sector)
    blocked = []
    for pat, pr in prio.items():
        if pr == "P0":
            r = el.assess(pat, el.frontmatter(os.path.join(ROOT, "knowledge", "journey-patterns", pat + ".md")), smap, prio)
            if r["status"] != "eligible":
                blocked.append((pat, r["reasons"]))
    check(f"eligibility: {sector} must-have events open every P0 pattern {blocked or ''}".rstrip(), not blocked)
    std = {e for f in os.listdir(os.path.join(ROOT, "knowledge", "journey-patterns")) if f.endswith(".md")
           for e in el.flow_list(el.frontmatter(os.path.join(ROOT, "knowledge", "journey-patterns", f)).get("required_events"))}
    unknown = {s for v in el.stand_ins(sector).values() for s in v} - std
    check(f"eligibility: {sector} stand-ins point at events some pattern requires {unknown or ''}".rstrip(), not unknown)
p = write("sm.json", {"tier": "T2", "sector": "ecommerce", "events": [{"name": "payment_failed", "mapping": "mapped", "usable": True}]})
check("eligibility: an off-sector pattern with tracked events is mentioned", "payment-failure is not in the" in run("eligibility.py", p)[1])
p = write("sm.json", {"tier": "T1", "sector": "ecommerce", "events": ["purchase"]})
rc, out = run("eligibility.py", p)
check("eligibility: a malformed stage map gives an error, not a traceback", rc == 2 and "Traceback" not in out)

# --- copy checks
for body in ("Sepette %50!", "50% daha ucuz", "yüzde elli indirim", "Half off everything", "1 alana 1 bedava", "-50% today"):
    check(f"copy: over-cap offer caught: {body}", "Discount Limit Violation" in copy_result(body)[1])
for body in ("%100 pamuk tişörtte %10 indirim", "%95 müşteri memnuniyeti, indirim yok"):
    check(f"copy: other percentages are not offers: {body}", "Discount Limit Violation" not in copy_result(body)[1])
for body in ("Merhaba {name}", "Merhaba {{name}"):
    check(f"copy: broken placeholder caught: {body}", "Broken Variable" in copy_result(body)[1])
out = copy_result("Merhaba {{nmae}}", extra="\n**Personalization variables used:** `{{name}}`")[1]
check("copy: undeclared variable is mentioned", "nmae used but not listed" in out)
check("copy: 'Filtre: orta' is not the 're: ' spam prefix", "'re: '" not in copy_result("Filtre: orta")[1])
check("copy: 'Subject / Title' has the subject's ceiling", "Limit Inflation" in copy_result("x" * 60, field="Subject / Title", limit=150)[1])
check("copy: an unknown field name is mentioned", "not a field of email" in copy_result("x", field="Blurb")[1])
check("copy: a URL with onay=1 is not markup", "markup" not in copy_result("https://marka.com/k?onay=1 adresinde")[1])
check("copy: an event handler is markup", "markup" in copy_result("<b onclick=x()>a</b>")[1])
check("copy: 'non-stop' is not an opt-out", "Missing Opt-out" in copy_result("Non-stop kargo", channel="sms", fallback="Reply STOP to opt out")[1])
check("copy: an SMS fallback needs the opt-out too", "SMS fallback has no opt-out" in copy_result("Hi. Reply STOP to opt out", channel="sms")[1])
write(f"_copy/../{JID}.json", {"nodes": [{"id": "s1", "kind": "message", "purpose": "transactional"}]})
t = doc("Ödemen alınamadı. %10 indirim seni bekliyor.", name=f"_copy/{JID}")
check("copy: a promotion in a transactional message fails", "Purpose Violation" in run("validate_output.py", "copy", t, "--max-discount", "10", "--sector", "ecommerce")[1])
t = doc("Ödemen alınamadı", channel="sms", fallback="Ödemen alınamadı", name=f"_copy/{JID}")
check("copy: a transactional SMS needs no marketing opt-out", "Opt-out" not in run("validate_output.py", "copy", t, "--max-discount", "10", "--sector", "ecommerce")[1])

# --- copy page
step = cc.derive(doc("One<br>two & <b>x</b>", extra="\n**Reviewer notes:** check the claim"))["steps"][0]
html = step["variants"][0]["fields"][0][1]
check("copy page: <br> is a line break, other tags stay text", "One<br>two" in html and "&lt;b&gt;" in html)
check("copy page: the reviewer's note is shown", step.get("note") == "check the claim")

# --- journey graph


def errors(mut, **kw):
    d = copy.deepcopy(BASE)
    mut(d)
    return [m for lvl, m, _ in jg.analyze(d, **kw)["findings"].items if lvl == "error"]


def first_decision(d):
    return next(n for n in d["nodes"] if n["kind"] == "decision" and (n["signal"].get("type") in ("event", "click")))


def exit_at_entry(d):
    d["exit"]["exit_conditions"].append({"event": d["trigger"]["value"], "check": ["entry", "before_each_send"]})


check("journey: the example has no errors", not errors(lambda d: None))
check("journey: the trigger can't also be an exit at entry", any("both the trigger" in e for e in errors(exit_at_entry)))


def one_branch(d):
    n = first_decision(d)
    n["branches"] = [b for b in n["branches"] if b["when"] == "occurred"]
    n.pop("default", None)


check("journey: a decision needs a route for 'not occurred'", any("no route for 'not_occurred'" in e for e in errors(one_branch)))
for name in ("Email Opened", "openedEmail", "eposta_acildi", "email_open"):
    check(f"journey: open event recognised: {name}", jg.is_open_name(name))
check("journey: app_open is not an email open", not jg.is_open_name("app_open") and not jg.is_open_name("first_open"))
consent = [c["event"] for c in BASE["exit"]["exit_conditions"] if jg.CONSENT_EXIT.search(c["event"])]
inv = sorted(jg.referenced_events(BASE, {n["id"]: n for n in BASE["nodes"]}) - set(consent))
check("journey: a consent exit needs no analytics event", bool(consent) and not errors(lambda d: None, inventory=inv))

# --- canvas
d = copy.deepcopy(BASE)
n = first_decision(d)
for b in n["branches"]:
    b["label"] = "YES" if b["when"] == "occurred" else "NO"
n["unmeasurable"] = next(b["next"] for b in n["branches"] if b["when"] == "not_occurred")
labels = []


def walk(node):
    kids = [c.get("label") for c in node.get("children") or []]
    if "YES" in kids:
        labels.append(kids)
    for c in node.get("children") or []:
        walk(c["node"])


walk(bc.journey_to_canvas(d)["root"])
check("canvas: 'unmeasurable' keeps its own label", bool(labels) and all(k.count("NO") == 1 and "Ölçülemedi" in k for k in labels))
node = {"from": "node", "node": "s1", "offset": "PT44H"}
check("canvas: timing names the card, not its id", bc.anchor_text_tr(node, lambda _: "İlk mesaj") == "“İlk mesaj” sonrası 44 saat")
check("canvas: an HTML comment can't break the script", "<!--" not in bc._js_safe('"<!--<script>"'))

# --- input: same verdict on every Python
for v in ("202601011300", "2026-01-15T10:00:00+0300", "2026-01-15 10:00:00.12345 UTC", "2026-01-15 10:00:00+03", "1/15/26"):
    ts = vi.parse_ts(v, "mdy")
    check(f"input: timestamp accepted: {v}", bool(ts) and ts > 0)
check("input: 1970 is not a plausible event time", vi.parse_ts("1970-01-01T00:00:00+00:00") == -1)
check("input: time_zone, Date range and birth_date are not event times",
      not any(vi.is_time_col(h) for h in ("time_zone", "Date range", "birth_date")) and vi.is_time_col("event_date"))
p = write("late.csv", "event,note\n" + "".join(f"ev{i},plain text number {i}\n" for i in range(4000)) + 'ev0,"he said ""hi"", ok"\n\n')
check("input: late quotes and a trailing blank line are accepted", run("validate_input.py", p)[0] == 0)
p = write("pii.csv", "event,parameter\n" + "sign_up,eposta_adresi\n" * 9)
check("input: a personal-data parameter is mentioned", "personal data" in run("validate_input.py", p)[1])

# --- portfolio, 'all' mode, dossier
p = write("allmode/a.json", '{"nodes": [')
check("all mode: a cut-off JSON fails", run("validate_output.py", "all", os.path.dirname(p))[0] == 1)
base = {"schema_version": "1.0", "brand": "x", "external_journeys_status": "none_reported", "audience_overlaps": [["a", "b"]],
        "journeys": [{"id": f"ecom-winback-0{i}", "pattern": "winback", "stage": "winback", "priority": "P0", "channels": ["email"],
                      "audience_group": g, "est_msgs_per_week": {"email": m}} for i, (g, m) in enumerate((("all", 2), ("a", 1), ("b", 1)), 1)]}
out = run("validate_output.py", "portfolio", write("p.json", base))[1]
check("portfolio: journeys for everyone count once in an overlap", "Frequency Cap" not in out)
base["journeys"][0]["est_msgs_per_week"]["email"] = 3
check("portfolio: a real overlap breach is still caught", "Frequency Cap" in run("validate_output.py", "portfolio", write("p.json", base))[1])
p = write("dossier.md", "**Tier:** T1 · **DQS:** 140/100 · reliability: healthy\n")
check("dossier: a DQS above 100 fails", run("validate_output.py", "dossier", p)[0] == 1)

# --- run bookkeeping
FZ = os.path.join(TMP, "run")
OTHER = "ecom-abandoned-cart-02"


def start(*a):
    return run("finalize_run.py", "start", FZ, *a)


start("--scope", JID, OTHER)
for j in (JID, OTHER):
    write(f"run/{j}.json", dict(BASE, id=j))
    write(f"run/{j}.md", "x")
rc, out = start("--scope", JID)
check("run: journeys that leave the folder are named", OTHER in out and "--keep all" in out)
check("run: an interrupted run's files really are archived", not os.path.exists(os.path.join(FZ, f"{JID}.json")))
check("run: --keep all works when there is nothing else to keep", start("--scope", JID, "--keep", "all")[0] == 0)
MD = "# T\n\n## 5. Steps\n\nplaceholder\n\n## 8. Flow diagram\n\nplaceholder\n\n## 9. Notes\n\nmine\n"
write(f"run/{JID}.json", BASE if BASE["id"] == JID else dict(BASE, id=JID))
md = write(f"run/{JID}.md", MD)
run("finalize_run.py", "finish", FZ)
check("run: a first render is not called a hand edit", "edited by hand" not in run("finalize_run.py", "finish", FZ)[1])
with open(md, encoding="utf-8") as f:
    t = f.read()
write(f"run/{JID}.md", t.replace("## 8. Flow", "MY EDIT\n\n## 8. Flow"))
out = run("finalize_run.py", "finish", FZ)[1]
saved = [os.path.join(b, f) for b, _, fs in os.walk(os.path.join(FZ, "runs")) for f in fs if "hand-edits" in b]
check("run: a hand edit of a rendered section is announced and saved",
      "edited by hand" in out and any("MY EDIT" in open(s, encoding="utf-8").read() for s in saved))
write("run/run-manifest.json", '{"run_id": "2026')
rc, out = start("--scope", JID)
check("run: a cut-off manifest gives an error, not a traceback", rc == 2 and "Traceback" not in out)

subprocess.run(["rm", "-rf", TMP], check=False)
sys.exit(1 if BAD else 0)
