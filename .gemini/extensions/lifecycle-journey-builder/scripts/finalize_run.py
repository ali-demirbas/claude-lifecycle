#!/usr/bin/env python3
"""Run bookkeeping for lifecycle-journeys, done by code instead of model turns.

  start  <outdir> --scope <journey-id> [...] [--keep <journey-id> ...|all] [--mode single|portfolio]
      Archives the previous run (its manifest, dossier, canvas and every file its
      manifest listed) into <outdir>/runs/<old-run-id>/, then opens a new run:
      a unique run id and the list of journeys in scope. --keep carries journeys
      of the previous run into this one unchanged (their files and the registry
      are copied to the archive instead of moved), so journeys can be added to an
      existing portfolio; `finish` re-checks the whole portfolio.

  finish <outdir> [--max-discount N] [--sector SLUG]
      For the journeys in scope only (nothing else in the folder leaks in):
        1. validates each journey JSON (the canonical artifact);
        2. renders the mechanical doc sections (§5 table, §8 diagram) from it,
           leaving narrative sections untouched;
        3. refreshes the registry's mechanical fields from the journey files
           (file, pattern, stage, priority, channels, computed weekly load),
           keeping the judgment fields the model wrote (audience groups,
           overlaps, existing journeys, breach policy); entries outside the
           scope are dropped;
        4. validates registry, dossier and copy;
        5. builds the canvas only if nothing failed;
        6. writes run-manifest.json with sha256 of every delivered file,
           readiness per journey and the validator result.
      Exit 0 passed · 3 delivered but unverified/draft · 1 failed (no canvas,
      manifest status "failed") · 2 usage error.

It never edits a journey's design: JSON content is read, not rewritten.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import eligibility  # noqa: E402
import journey_graph as jg  # noqa: E402
import journey_render as jr  # noqa: E402

VO = os.path.join(HERE, "validate_output.py")
REVIEW_STATUS_RE = re.compile(r"\*\*Review status:\*\*\s*(.+)$", re.M)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_validator(*args):
    r = subprocess.run([sys.executable, VO, *args], capture_output=True, text=True)
    summary = next((ln for ln in r.stdout.splitlines() if ln.startswith("validator ")), "")
    problems = [ln.strip() for ln in r.stdout.splitlines()
                if ln.startswith("FAIL") or "unverifiable (critical)" in ln]
    if r.returncode not in (0, 3) and not problems:
        # a traceback or a usage error: never silently a pass
        tail = (r.stderr.strip() or r.stdout.strip()).splitlines()[-1:] or ["no output"]
        problems = [f"FAIL: validator exited {r.returncode} without findings: {tail[0][:200]}"]
        r.returncode = 1
    return r.returncode, summary, problems


def sort_problems(code, probs, prefix, failures, unverified):
    """A failed validator run also prints its open items; only the FAIL lines are failures."""
    if code not in (1, 3):
        return
    for p in probs:
        (failures if code == 1 and p.startswith("FAIL") else unverified).append(prefix + p)


def load_manifest(outdir):
    p = os.path.join(outdir, "run-manifest.json")
    return (load_object(p), p) if os.path.isfile(p) else (None, p)


class Unreadable(Exception):
    pass


def load_object(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise Unreadable(f"{path} can't be read ({e}); fix it, or move it away and start a new run") from e
    if not isinstance(d, dict):
        raise Unreadable(f"{path} must hold one JSON object, not a {type(d).__name__}")
    return d


def save_json(path, d):
    """Write beside, then swap in: a stopped run never leaves half a file."""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)


ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*-[0-9]{2}$")
RUN_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")


def cmd_start(a):
    bad = [s for s in a.scope if not ID_RE.match(s)]
    if bad:
        print(f"error: journey ids must match <sector>-<pattern>-<nn>: {bad}", file=sys.stderr)
        return 2
    os.makedirs(a.outdir, exist_ok=True)
    old, mpath = load_manifest(a.outdir)
    keep = list(dict.fromkeys(a.keep))
    previous = ((old or {}).get("scope") or {}).get("journeys", [])
    if keep == ["all"]:
        keep = [j for j in previous if j not in a.scope]
        if not keep:
            a.keep = []  # nothing else to carry over (a first run, or the only journey is being redone): not an error
    if set(keep) & set(a.scope):
        print(f"error: {sorted(set(keep) & set(a.scope))} given to both --scope (design anew) and --keep "
              f"(carry over unchanged)", file=sys.stderr)
        return 2
    lost = [j for j in keep if j not in previous or not all(
        os.path.isfile(os.path.join(a.outdir, f"{j}{ext}")) for ext in (".json", ".md"))]
    if lost or (a.keep and not keep):
        print(f"error: nothing to keep for {lost or a.keep}: not in the previous run ({previous}), or its files are "
              f"missing", file=sys.stderr)
        return 2
    kept_files = {f"{j}{ext}" for j in keep for ext in (".json", ".md")} | {
        os.path.join("_copy", f"{j}{ext}") for j in keep for ext in (".md", ".canvas.json")}
    if keep:
        kept_files.add("portfolio.json")  # audience groups, overlaps and existing journeys were judged, not computed
    scope = keep + a.scope
    if old:
        old_id = str(old.get("run_id", ""))
        if not RUN_ID_RE.match(old_id):
            # a manifest from before the run-id format: archive it under a safe name instead of refusing
            old_id = "legacy-" + (re.sub(r"[^A-Za-z0-9-]", "-", old_id).strip("-")[:40] or
                                  hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()[:8])
        dest = os.path.join(a.outdir, "runs", old_id)
        os.makedirs(dest, exist_ok=True)
        listed = [f["path"] for f in old.get("files", [])] + ["dossier.md", "canvas.html", "_meta.json",
                                                              "iletisim-metinleri.html", "message-copy.html",
                                                              "run-manifest.json"]
        # an interrupted run has no file list yet, so its journeys are named from its scope
        listed += [p for j in previous if ID_RE.match(str(j))
                   for p in (f"{j}.json", f"{j}.md", f"_copy/{j}.md", f"_copy/{j}.canvas.json")]
        listed = [p for p in listed if not os.path.isabs(p) and ".." not in p.split("/")]
        moved = 0
        for rel in dict.fromkeys(listed):
            src = os.path.join(a.outdir, rel)
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
                (shutil.copy2 if rel in kept_files else shutil.move)(src, os.path.join(dest, rel))
                moved += 1
        print(f"archived run {old.get('run_id')} ({moved} files) -> runs/{old.get('run_id')}/")
    run_id = dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    manifest = {"run_id": run_id, "started_at": dt.datetime.now().isoformat(timespec="seconds"),
                "scope": {"mode": a.mode, "journeys": scope}, "status": "in_progress"}
    if keep:
        manifest["scope"]["kept_from_previous_run"] = keep
        manifest["rendered"] = {j: h for j, h in ((old or {}).get("rendered") or {}).items() if j in keep}
    if a.mode == "single":
        manifest["scope"]["note"] = ("single-journey run: other patterns' eligibility and portfolio coverage "
                                     "were not reviewed")
    save_json(mpath, manifest)
    print(f"run {run_id} · scope {a.mode}: {', '.join(scope)}" + (f" (kept: {', '.join(keep)})" if keep else ""))
    redone = [j for j in previous if j in a.scope]
    if redone:
        print(f"note: {', '.join(redone)} existed in the previous run and will be designed anew; its old files are in "
              f"the archive. To carry it over unchanged, use --keep.")
    left = [j for j in previous if j not in scope]
    if left:
        print(f"note: {len(left)} journey(s) of the previous run are NOT in this one and left the working folder: "
              f"{', '.join(left)}. They are only in the archive now. To keep them in the portfolio, start with "
              f"--keep all.")
    return 0


def replace_section(md, heading_re, body):
    m = re.search(heading_re, md, re.M)
    if not m:
        return md, False
    start = m.end()
    nxt = re.search(r"^## ", md[start:], re.M)
    end = start + nxt.start() if nxt else len(md)
    return md[:start] + "\n\n" + body.strip() + "\n\n" + md[end:].lstrip("\n"), True


def section_body(md, heading_re):
    m = re.search(heading_re, md, re.M)
    if not m:
        return ""
    nxt = re.search(r"^## ", md[m.end():], re.M)
    return md[m.end(): m.end() + nxt.start() if nxt else len(md)].strip()


MECHANICAL = (r"^## 5\. Steps[^\n]*$", r"^## 8\. Flow diagram[^\n]*$")


def mechanical_hash(md):
    """Hash of the two sections this script renders, to notice a hand edit before overwriting it."""
    return hashlib.sha256("\0".join(section_body(md, h) for h in MECHANICAL).encode("utf-8")).hexdigest()


def cmd_finish(a):
    manifest, mpath = load_manifest(a.outdir)
    if not manifest:
        print("error: no run-manifest.json — run `finalize_run.py start` first", file=sys.stderr)
        return 2
    scope = manifest["scope"]["journeys"]
    failures, unverified, files, journeys, notes = [], [], [], {}, []
    for jid in scope:
        jp, mp = os.path.join(a.outdir, f"{jid}.json"), os.path.join(a.outdir, f"{jid}.md")
        if not os.path.isfile(jp):
            failures.append(f"{jid}: journey JSON missing ({jid}.json)")
            continue
        code, summary, probs = run_validator("journey", jp)
        try:
            doc = load_object(jp)
        except Unreadable as e:
            failures.append(f"{jid}: journey JSON unreadable: {e}")
            files.append(jp)
            continue
        journeys[jid] = {"readiness": doc.get("readiness"), "open_items": doc.get("open_items", []),
                         "validator": summary, "exit": code}
        sort_problems(code, probs, f"{jid}: ", failures, unverified)
        files.append(jp)
        if not os.path.isfile(mp):
            failures.append(f"{jid}: journey doc missing ({jid}.md)")
            continue
        try:
            if jg.is_v2(doc) and code != 1:
                md = open(mp, encoding="utf-8").read()
                was = (manifest.get("rendered") or {}).get(jid)
                if was and was != mechanical_hash(md):
                    saved = os.path.join("runs", manifest["run_id"] + "-hand-edits", f"{jid}.md")
                    os.makedirs(os.path.dirname(os.path.join(a.outdir, saved)), exist_ok=True)
                    shutil.copy2(mp, os.path.join(a.outdir, saved))
                    notes.append(f"{jid}.md: section 5 or 8 was edited by hand. Both are rendered from {jid}.json, so "
                                 f"the edit was replaced; the edited doc is saved at {saved}. Make the change in the "
                                 f"JSON to keep it.")
                md, ok5 = replace_section(md, r"^## 5\. Steps[^\n]*$", jr.render_step_table(doc))
                md, ok8 = replace_section(md, r"^## 8\. Flow diagram[^\n]*$", jr.render_mermaid(doc))
                if not (ok5 and ok8):
                    failures.append(f"{jid}: doc lacks the '## 5. Steps' / '## 8. Flow diagram' headings the "
                                    f"template requires; the mechanical sections could not be rendered")
                open(mp, "w", encoding="utf-8").write(md)
                manifest.setdefault("rendered", {})[jid] = mechanical_hash(md)
            if code != 1:  # a failed journey's doc was not re-rendered; its consistency verdict would only mislead
                ccode, _, cprobs = run_validator("consistency", mp, jp)
                if ccode == 1:
                    failures.extend(f"{jid}: {p}" for p in cprobs)
        except Exception as e:  # noqa: BLE001  a render crash is a failed run, not a traceback
            failures.append(f"{jid}: rendering the doc failed: {type(e).__name__}: {e}")
        files.append(mp)
    # the journey may not claim more than this run's own data assessment supports
    smap_p = os.path.join(a.outdir, "stage-map.json")
    smap = {}
    if os.path.isfile(smap_p):
        try:
            smap = load_object(smap_p)
        except Unreadable:
            failures.append("stage-map.json is unreadable")
    else:
        unverified.append("stage-map.json missing: the journeys' DQS, tier and depth could not be checked against "
                          "this run's data assessment")
    run_dqs, run_tier = smap.get("dqs"), smap.get("tier")
    depth_rank = {"simple": 0, "standard": 1, "branched": 2}
    allowed_depth = (None if run_dqs is None else "branched" if run_dqs >= 70 else "standard" if run_dqs >= 40
                     else "simple")
    if smap.get("volume_capped") and allowed_depth == "branched":
        allowed_depth = "standard"  # DQS hard rule: low volume caps depth at standard
    for jid in scope:
        jp = os.path.join(a.outdir, f"{jid}.json")
        try:
            d = load_object(jp)
        except Unreadable:
            continue
        known = {x.get(k) for x in smap.get("events") or [] for k in ("name", "canonical")} | {
            x.get("name") for x in smap.get("attributes") or []}
        known |= {std for k, stds in eligibility.stand_ins(smap.get("sector")).items() if k in known for std in stds}
        extra = sorted(x for x in set(d.get("events_available") or []) - known if not jg.CONSENT_EXIT.search(str(x)))
        if smap.get("events") and extra:
            unverified.append(f"{jid}: lists {', '.join(extra)} as available, but the stage map doesn't have "
                              f"{'it' if len(extra) == 1 else 'them'}; confirm the tracking before launch")
        if run_dqs is not None and isinstance(d.get("dqs"), (int, float)) and d["dqs"] > run_dqs:
            failures.append(f"{jid}: claims DQS {d['dqs']}, this run's assessment scored {run_dqs}")
        if run_tier and d.get("data_tier") and str(run_tier).split("-")[0] != d["data_tier"]:
            failures.append(f"{jid}: claims tier {d['data_tier']}, this run's data is {run_tier}")
        if allowed_depth and d.get("depth_class") in depth_rank and \
                depth_rank[d["depth_class"]] > depth_rank[allowed_depth]:
            failures.append(f"{jid}: depth '{d['depth_class']}' exceeds what this run's data supports "
                            f"('{allowed_depth}')")
        if smap.get("volume_capped") and (d.get("measurement") or {}).get("design") == "holdout":
            unverified.append(f"{jid}: holdout design on a low-volume run; state what the volume can detect or use "
                              f"none_low_volume with an alternative")
    # registry: mechanical fields from the journey files, judgment fields kept
    ppath = os.path.join(a.outdir, "portfolio.json")
    reg = load_object(ppath) if os.path.isfile(ppath) else {}
    reg.setdefault("schema_version", "2.0")
    if not reg.get("brand"):
        reg.setdefault("project", os.path.basename(os.path.abspath(a.outdir)))
    reg.setdefault("frequency_policy", {"window": "P7D", "on_breach": "defer"})
    reg.setdefault("external_journeys_status", "unknown")
    reg["scope"] = manifest["scope"]["mode"]
    old = {j.get("id"): j for j in reg.get("journeys", [])}
    entries = []
    for jid in scope:
        jp = os.path.join(a.outdir, f"{jid}.json")
        if not os.path.isfile(jp):
            continue
        try:
            doc = json.load(open(jp, encoding="utf-8"))
            res = jg.analyze(doc)
        except Exception as e:  # noqa: BLE001
            failures.append(f"{jid}: registry refresh failed: {type(e).__name__}: {e}")
            continue
        e = dict(old.get(jid, {}))
        e.update({"id": jid, "file": f"{jid}.json", "pattern": doc.get("pattern"), "stage": doc.get("stage"),
                  "priority": doc.get("priority"),
                  "channels": sorted({n.get("channel") for n in doc.get("nodes", [])
                                      if n.get("kind") == "message" and n.get("channel")}),
                  "est_msgs_per_week": {k: v for k, v in res["freq"].items() if k != "total"}})
        e.setdefault("audience_group", jid)
        entries.append(e)
    reg["journeys"] = entries
    save_json(ppath, reg)
    code, summary, probs = run_validator("portfolio", ppath)
    # the journeys' own findings are already listed above, under each journey
    sort_problems(code, [p for p in probs if not re.search(r": journey '[^']+' \([^)]*\): ", p)] or
                  (probs if code == 1 and not failures else []), "portfolio: ", failures, unverified)
    files.append(ppath)
    dpath = os.path.join(a.outdir, "dossier.md")
    if os.path.isfile(dpath):
        code, _, probs = run_validator("dossier", dpath)
        sort_problems(code, probs, "dossier: ", failures, unverified)
        files.append(dpath)
    else:
        failures.append("dossier: dossier.md is missing; write it before finish so it is validated and hashed")
    copies = [cp for cp in sorted(glob.glob(os.path.join(a.outdir, "_copy", "*.md")))
              if os.path.basename(cp)[:-3] in scope]
    if copies and (a.max_discount is None or not a.sector):
        failures.append("copy: finish needs --max-discount and --sector when copy is in scope; without them the "
                        "discount ceiling and the sector's banned words are not checked")
    for cp in sorted(glob.glob(os.path.join(a.outdir, "_copy", "*.md"))):
        jid = os.path.basename(cp)[:-3]
        if jid not in scope:
            continue
        args = ["copy", cp] + (["--max-discount", str(a.max_discount)] if a.max_discount is not None else []) \
            + (["--sector", a.sector] if a.sector else [])
        code, _, probs = run_validator(*args)
        sort_problems(code, probs, f"copy {jid}: ", failures, unverified)
        files.append(cp)
        status_m = REVIEW_STATUS_RE.search(open(cp, encoding="utf-8").read())
        review = status_m.group(1).strip() if status_m else ""
        if "unresolved" in review.lower():
            unverified.append(f"copy {jid}: review left unresolved blocks: {review}")
        elif sum(mark in review for mark in ("✅", "⚠", "⚖")) != 1:
            failures.append(f"copy {jid}: not reviewed (Review status: {review or 'missing'}); run copy-reviewer and "
                            f"write its verdict into the doc")
    if copies and not any(os.path.isfile(os.path.join(a.outdir, n)) for n in ("iletisim-metinleri.html",
                                                                              "message-copy.html")):
        unverified.append("copy: the copy canvas (iletisim-metinleri.html / message-copy.html) was not built")
    for name in ("iletisim-metinleri.html", "message-copy.html"):
        cc = os.path.join(a.outdir, name)
        if os.path.isfile(cc):
            ccode, _, cprobs = run_validator("canvas", cc, "--template", os.path.join(ROOT, "templates", "copy-canvas.html"))
            if ccode == 1:
                failures.extend(f"{name}: {p}" for p in cprobs)
            files.append(cc)
    for cj in sorted(glob.glob(os.path.join(a.outdir, "_copy", "*.canvas.json"))):
        jid = os.path.basename(cj)[: -len(".canvas.json")]
        md = os.path.join(a.outdir, "_copy", f"{jid}.md")
        if jid in scope and os.path.isfile(md):
            ccode, _, cprobs = run_validator("copy-canvas", md, cj)
            if ccode == 1:
                failures.extend(f"copy canvas {jid}: {p}" for p in cprobs)
            files.append(cj)
    canvas = "skipped (validation failed)" if failures else "not built"
    stale = os.path.join(a.outdir, "canvas.html")
    if failures and os.path.isfile(stale):
        os.replace(stale, stale + ".stale")  # never leave a previous canvas next to a failed run
    if not failures:
        meta_path = os.path.join(a.outdir, "_meta.json")
        if not os.path.isfile(meta_path):
            json.dump({"title": "Lifecycle journeys", "eyebrow": "Journey canvas", "h1": "Journeys",
                       "lede": f"{len(scope)} journey(s) for review.", "holdout_tip": "",
                       "data_note": ""}, open(meta_path, "w", encoding="utf-8"))
        out = os.path.join(a.outdir, "canvas.html")
        r = subprocess.run([sys.executable, os.path.join(HERE, "build_canvas.py"), "--template",
                            os.path.join(ROOT, "templates", "canvas.html"), "--from-journeys",
                            *[os.path.join(a.outdir, f"{j}.json") for j in scope], "--meta", meta_path,
                            "--out", out], capture_output=True, text=True)
        canvas = "built" if r.returncode == 0 and os.path.isfile(out) else f"failed: {r.stderr.strip()[:200]}"
        if os.path.isfile(out) and r.returncode == 0:
            files.append(out)
        else:
            failures.append(f"canvas: {canvas}")
    status = "failed" if failures else ("unverified" if unverified or
                                        any(j["readiness"] == "draft" for j in journeys.values()) else "passed")
    vline = subprocess.run([sys.executable, VO, "dossier", "/dev/null"], capture_output=True, text=True).stdout
    vver = next((ln for ln in vline.splitlines() if ln.startswith("validator ")), "").split(" · ")[:2]
    manifest.update({"finished_at": dt.datetime.now().isoformat(timespec="seconds"), "status": status,
                     "validator": " · ".join(vver), "journeys": journeys, "canvas": canvas,
                     "failures": failures, "unverified": unverified,
                     "files": [{"path": os.path.relpath(f, a.outdir), "sha256": sha(f)} for f in files]})
    save_json(mpath, manifest)
    print(f"run {manifest['run_id']}: {status} · {len(journeys)} journey(s) · canvas {canvas}")
    for label, items, cap in (("FAIL", failures, 20), ("UNVERIFIED", unverified, 8), ("note:", notes, 20)):
        for x in items[:cap]:
            print(f"  {label} {x}")
        if len(items) > cap:
            print(f"  ... and {len(items) - cap} more {label} item(s), all in run-manifest.json")
    return 1 if failures else (3 if status == "unverified" else 0)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("outdir")
    s.add_argument("--scope", nargs="+", required=True)
    s.add_argument("--keep", nargs="+", default=[], metavar="ID",
                   help="journeys of the previous run to carry over unchanged ('all' for every one)")
    s.add_argument("--mode", choices=["single", "portfolio"], default="portfolio")
    f = sub.add_parser("finish")
    f.add_argument("outdir")
    f.add_argument("--max-discount", type=float)
    f.add_argument("--sector")
    a = ap.parse_args(argv)
    try:
        return cmd_start(a) if a.cmd == "start" else cmd_finish(a)
    except Unreadable as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
