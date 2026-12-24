"""Strict JSON <-> dataclass mapping for untrusted projects and themes.

One declaration gives three things: defaults, validation (type, range, length, choices, pattern) and the published
JSON Schema. Unknown keys are errors, so data written by a newer version is refused instead of silently dropped.
"""

from __future__ import annotations

import dataclasses
import math
import re
import types
import typing
from functools import lru_cache
from typing import Any, Literal, TypeVar, Union

from lyritty.errors import InputError

T = TypeVar("T")
#: C0 and C1 controls, except tab and line ends. Printed in a terminal they could move the cursor, clear the screen or
#: rename the window, so no text from a file or from the network keeps them.
_CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def plain(text: str) -> str:
    return _CONTROLS.sub("", text)


def spec(
    default: Any = dataclasses.MISSING,
    *,
    lo: float | None = None,
    hi: float | None = None,
    max_len: int | None = None,
    pattern: str | None = None,
    factory: Any = dataclasses.MISSING,
) -> Any:
    """A dataclass field with validation limits. `lo`/`hi` also apply to the items of a numeric tuple."""
    return dataclasses.field(
        **({"default": default} if default is not dataclasses.MISSING else {}),
        **({"default_factory": factory} if factory is not dataclasses.MISSING else {}),
        metadata={"lo": lo, "hi": hi, "max_len": max_len, "pattern": pattern},
    )


@lru_cache(maxsize=128)
def _hints(cls: Any) -> dict[str, Any]:
    return typing.get_type_hints(cls)


def to_json(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, tuple | list):
        return [to_json(v) for v in value]
    return value


def from_json[T](cls: type[T], data: Any, where: str = "") -> T:
    if not isinstance(data, dict):
        raise _bad(where, "must be an object")
    hints = _hints(typing.cast(Any, cls))
    fields = {f.name: f for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
    unknown = sorted(set(data) - set(fields))
    if unknown:
        raise _bad(where, f"has unknown field '{unknown[0][:40]}'")
    values = {}
    for name, f in fields.items():
        path = f"{where}.{name}" if where else name
        if name in data:
            values[name] = _decode(hints[name], data[name], f.metadata, path)
        elif f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING:
            raise _bad(path, "is required")
    try:
        return cls(**values)
    except ValueError as exc:
        raise _bad(where, str(exc)) from exc


def _bad(where: str, problem: str) -> InputError:
    return InputError("invalid-data", f"{where or 'document'} {problem}.")


def _decode(hint: Any, value: Any, meta: Any, path: str) -> Any:
    origin, args = typing.get_origin(hint), typing.get_args(hint)
    if origin in (Union, types.UnionType):
        if value is None:
            if type(None) in args:
                return None
            raise _bad(path, "must not be null")
        return _decode(next(a for a in args if a is not type(None)), value, meta, path)
    if origin is Literal:
        if value not in args or isinstance(value, bool):
            raise _bad(path, "must be one of " + ", ".join(map(str, args)))
        return value
    if origin is tuple:
        if not isinstance(value, list):
            raise _bad(path, "must be a list")
        limit = meta.get("max_len")
        if limit is not None and len(value) > limit:
            raise _bad(path, f"has more than {limit} items")
        if args[-1] is Ellipsis:
            return tuple(_decode(args[0], v, {**meta, "max_len": None}, f"{path}[{i}]") for i, v in enumerate(value))
        if len(value) != len(args):
            raise _bad(path, f"must have {len(args)} items")
        return tuple(_decode(a, v, meta, f"{path}[{i}]") for i, (a, v) in enumerate(zip(args, value, strict=True)))
    if dataclasses.is_dataclass(hint):
        return from_json(typing.cast(type, hint), value, path)
    if hint is bool:
        if not isinstance(value, bool):
            raise _bad(path, "must be true or false")
        return value
    if hint in (int, float):
        ok = isinstance(value, int) if hint is int else isinstance(value, int | float)
        if isinstance(value, bool) or not ok:
            raise _bad(path, "must be a whole number" if hint is int else "must be a number")
        if isinstance(value, float) and not math.isfinite(value):
            raise _bad(path, "must be a finite number")
        lo, hi = meta.get("lo"), meta.get("hi")
        if (lo is not None and value < lo) or (hi is not None and value > hi):
            raise _bad(path, f"must be between {lo} and {hi}")
        return hint(value)
    if hint is str:
        if not isinstance(value, str):
            raise _bad(path, "must be text")
        if len(value) > (meta.get("max_len") or 4000):
            raise _bad(path, "is too long")
        if meta.get("pattern") and not re.fullmatch(meta["pattern"], value):
            raise _bad(path, "has an invalid format")
        return plain(value)
    raise TypeError(f"unsupported field type at {path}: {hint!r}")


def json_schema(cls: type, title: str, schema_id: str) -> dict[str, Any]:
    defs: dict[str, Any] = {}
    root = _object_schema(cls, defs)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": schema_id,
        "title": title,
        **root,
        "$defs": defs,
    }


def _object_schema(cls: type, defs: dict[str, Any]) -> dict[str, Any]:
    hints = _hints(cls)
    props, required = {}, []
    for f in dataclasses.fields(cls):
        props[f.name] = _schema(hints[f.name], f.metadata, defs)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING:
            required.append(f.name)
    return {"type": "object", "additionalProperties": False, "properties": props, "required": required}


def _schema(hint: Any, meta: Any, defs: dict[str, Any]) -> dict[str, Any]:
    origin, args = typing.get_origin(hint), typing.get_args(hint)
    if origin in (Union, types.UnionType):
        inner = _schema(next(a for a in args if a is not type(None)), meta, defs)
        return {"anyOf": [inner, {"type": "null"}]}
    if origin is Literal:
        return {"enum": list(args)}
    if origin is tuple:
        if args[-1] is Ellipsis:
            out: dict[str, Any] = {"type": "array", "items": _schema(args[0], {**meta, "max_len": None}, defs)}
            if meta.get("max_len") is not None:
                out["maxItems"] = meta["max_len"]
            return out
        return {
            "type": "array",
            "prefixItems": [_schema(a, meta, defs) for a in args],
            "minItems": len(args),
            "maxItems": len(args),
        }
    if dataclasses.is_dataclass(hint):
        name = typing.cast(type, hint).__name__
        if name not in defs:
            defs[name] = {}
            defs[name] = _object_schema(typing.cast(type, hint), defs)
        return {"$ref": f"#/$defs/{name}"}
    if hint is bool:
        return {"type": "boolean"}
    if hint is str:
        out = {"type": "string", "maxLength": meta.get("max_len") or 4000}
        if meta.get("pattern"):
            out["pattern"] = f"^(?:{meta['pattern']})$"
        return out
    out = {"type": "integer" if hint is int else "number"}
    if meta.get("lo") is not None:
        out["minimum"] = meta["lo"]
    if meta.get("hi") is not None:
        out["maximum"] = meta["hi"]
    return out
