#!/usr/bin/env python3
"""json_schema_lite must reach the same verdict, at the same paths, as `jsonschema`.

Runs every journey/portfolio JSON in the fixtures and examples, plus single-field
mutations of the passing example (drop, retype and out-of-range every value).
Skips with a message when `jsonschema` isn't installed; CI installs it.
"""
import copy
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import json_schema_lite as lite  # noqa: E402

try:
    import jsonschema
except ImportError:
    print("SKIP: jsonschema not installed, parity not compared")
    sys.exit(0)


def spots(node, path=()):
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for k, v in items:
        yield path + (k,)
        yield from spots(v, path + (k,))


def mutations(doc):
    for path in spots(doc):
        for change in ("drop", "", -1, 10**6, True, None, [], {"zz": 1}):
            d = copy.deepcopy(doc)
            parent = d
            for k in path[:-1]:
                parent = parent[k]
            if change == "drop":
                del parent[path[-1]]
            else:
                parent[path[-1]] = change
            yield d


bad = n = 0
for name in ("journey", "portfolio"):
    schema = json.load(open(os.path.join(ROOT, "templates", f"{name}.schema.json"), encoding="utf-8"))
    ref = jsonschema.Draft202012Validator(schema)
    docs = []
    for p in glob.glob(os.path.join(HERE, "fixtures", "**", "*.json"), recursive=True) + \
            glob.glob(os.path.join(ROOT, "examples", "**", "*.json"), recursive=True):
        try:
            docs.append(json.load(open(p, encoding="utf-8")))
        except ValueError:
            continue
    if name == "journey":
        docs += mutations(json.load(open(os.path.join(ROOT, "examples", "ecommerce-full-ga4",
                                                      "05-journey-cart-recovery.json"), encoding="utf-8")))
    else:
        docs += mutations(json.load(open(os.path.join(HERE, "fixtures", "acceptance",
                                                      "a6_portfolio_external_welcome.json"), encoding="utf-8")))
    for d in docs:
        n += 1
        want = {tuple(e.path) for e in ref.iter_errors(d)}
        got = {e.path for e in lite.iter_errors(schema, d)}
        if want != got:
            bad += 1
            if bad <= 5:
                print(f"FAIL {name}: jsonschema {sorted(map(str, want - got))} · lite only {sorted(map(str, got - want))}")
print(f"{n} documents compared, {bad} differ")
sys.exit(1 if bad else 0)
