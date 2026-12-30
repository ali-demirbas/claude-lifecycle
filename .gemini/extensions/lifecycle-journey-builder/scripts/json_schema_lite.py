#!/usr/bin/env python3
"""Dependency-free JSON Schema check for this repo's own schemas.

Installing the plugin runs no `pip install`, so a validator that needs the
`jsonschema` package silently checks less on most users' machines. This module
covers exactly the draft 2020-12 keywords templates/*.schema.json use and
raises on any other, so a schema can't grow a keyword that goes unchecked.
scripts/tests/schema_lite_parity.py compares it with `jsonschema` in CI.
"""
import re
from collections import namedtuple

Error = namedtuple("Error", "path message")
ANNOTATIONS = {"$schema", "$id", "$defs", "title", "description", "x-schema-version", "then", "else"}
TYPES = {
    "object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str), "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: not isinstance(v, bool) and (isinstance(v, int) or (isinstance(v, float) and v.is_integer())),
}


def _same(a, b):
    """JSON equality: Python's True == 1 is not equality in JSON."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return a == b


def iter_errors(schema, doc):
    return list(_walk(schema, doc, (), schema))


def _valid(node, v, root):
    return next(_walk(node, v, (), root), None) is None


def _walk(node, v, path, root):
    if node is True:
        return
    if node is False:
        yield Error(path, f"{v!r} is not allowed")
        return
    num, text, obj, arr = TYPES["number"](v), isinstance(v, str), isinstance(v, dict), isinstance(v, list)
    for key, arg in node.items():
        if key in ANNOTATIONS:
            continue
        if key == "$ref":
            target = root
            for part in arg.lstrip("#/").split("/"):
                target = target[part]
            yield from _walk(target, v, path, root)
        elif key == "type":
            names = arg if isinstance(arg, list) else [arg]
            if not any(TYPES[t](v) for t in names):
                yield Error(path, f"{v!r} is not of type {', '.join(map(repr, names))}")
        elif key == "enum":
            if not any(_same(v, x) for x in arg):
                yield Error(path, f"{v!r} is not one of {arg!r}")
        elif key == "const":
            if not _same(v, arg):
                yield Error(path, f"{arg!r} was expected")
        elif key == "required":
            for name in arg if obj else []:
                if name not in v:
                    yield Error(path, f"{name!r} is a required property")
        elif key == "properties":
            for name, sub in arg.items() if obj else []:
                if name in v:
                    yield from _walk(sub, v[name], path + (name,), root)
        elif key == "additionalProperties":
            extra = [k for k in v if k not in node.get("properties", {})] if obj else []
            if arg is False and extra:
                yield Error(path, "Additional properties are not allowed "
                                  f"({', '.join(map(repr, extra))} {'was' if len(extra) == 1 else 'were'} unexpected)")
            elif isinstance(arg, dict):
                for k in extra:
                    yield from _walk(arg, v[k], path + (k,), root)
        elif key == "propertyNames":
            for k in v if obj else []:
                yield from _walk(arg, k, path, root)
        elif key == "items":
            for i, x in enumerate(v) if arr else []:
                yield from _walk(arg, x, path + (i,), root)
        elif key == "contains":
            if arr and not any(_valid(arg, x, root) for x in v):
                yield Error(path, f"{v!r} does not contain items matching the given schema")
        elif key == "uniqueItems":
            if arg and arr and any(_same(x, y) for i, x in enumerate(v) for y in v[:i]):
                yield Error(path, f"{v!r} has non-unique elements")
        elif key in ("minItems", "minLength", "minProperties"):
            if {"minItems": arr, "minLength": text, "minProperties": obj}[key] and len(v) < arg:
                yield Error(path, f"{v!r} is too short" if v else f"{v!r} should be non-empty")
        elif key in ("maxItems", "maxLength", "maxProperties"):
            if {"maxItems": arr, "maxLength": text, "maxProperties": obj}[key] and len(v) > arg:
                yield Error(path, f"{v!r} is too long")
        elif key == "minimum":
            if num and v < arg:
                yield Error(path, f"{v!r} is less than the minimum of {arg}")
        elif key == "maximum":
            if num and v > arg:
                yield Error(path, f"{v!r} is greater than the maximum of {arg}")
        elif key == "exclusiveMinimum":
            if num and v <= arg:
                yield Error(path, f"{v!r} is less than or equal to the minimum of {arg}")
        elif key == "pattern":
            if text and not re.search(arg, v):
                yield Error(path, f"{v!r} does not match {arg!r}")
        elif key == "allOf":
            for sub in arg:
                yield from _walk(sub, v, path, root)
        elif key in ("anyOf", "oneOf"):
            hits = sum(_valid(sub, v, root) for sub in arg)
            if not hits:
                yield Error(path, f"{v!r} is not valid under any of the given schemas")
            elif key == "oneOf" and hits > 1:
                yield Error(path, f"{v!r} is valid under more than one of the given schemas")
        elif key == "not":
            if _valid(arg, v, root):
                yield Error(path, f"{v!r} should not be valid under {arg!r}")
        elif key == "if":
            branch = node.get("then" if _valid(arg, v, root) else "else")
            if branch is not None:
                yield from _walk(branch, v, path, root)
        else:
            raise ValueError(f"json_schema_lite does not support the keyword {key!r}; add it here before using it")
