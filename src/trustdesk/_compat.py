"""Workarounds for Windows Smart App Control (roadblock R16, ADR 0002).

Smart App Control blocks some unsigned native wheels on the development laptop. Each shim
below replaces only the piece TrustDesk's dependencies actually use, and only when the real
library fails to load, so Linux CI and other machines keep the real implementations.

- grpcio's `cygrpc`: ChromaDB imports it only to export OpenTelemetry spans over gRPC, which
  TrustDesk never enables (tracing uses OTLP over HTTP). We register a stand-in exporter.
- uuid-utils' `_uuid_utils`: langchain-core and langsmith (pulled in by LangGraph) call only
  `uuid_utils.compat.uuid7(timestamp=None, nanos=None)`. We provide a pure-Python RFC 9562 uuid7.
"""

from __future__ import annotations

import os
import sys
import time
import types
import uuid
from typing import Any

_EXPORTER = "opentelemetry.exporter.otlp.proto.grpc.trace_exporter"


class _DisabledOTLPSpanExporter:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("gRPC OTLP export is unavailable on this machine (Smart App Control).")


def ensure_chromadb_importable() -> bool:
    """Return True if the stand-in was installed, False if real grpc loaded."""
    try:
        import grpc  # noqa: F401
    except ImportError:
        stub = types.ModuleType(_EXPORTER)
        stub.OTLPSpanExporter = _DisabledOTLPSpanExporter  # type: ignore[attr-defined]
        sys.modules[_EXPORTER] = stub
        return True
    return False


def uuid7(timestamp: float | None = None, nanos: int | None = None) -> uuid.UUID:
    """RFC 9562 UUID version 7: 48-bit Unix time in ms, version, variant, 74 random bits."""
    if timestamp is None:
        ms = time.time_ns() // 1_000_000
    else:
        ms = int(timestamp) * 1000 + (nanos or 0) // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")  # 80 bits, 74 used
    value = (ms & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76  # version 7
    value |= ((rand >> 62) & 0xFFF) << 64  # rand_a, 12 bits
    value |= 0b10 << 62  # RFC 4122 variant
    value |= rand & ((1 << 62) - 1)  # rand_b, 62 bits
    return uuid.UUID(int=value)


def ensure_uuid_utils_importable() -> bool:
    """Return True if the pure-Python uuid7 stand-in was installed."""
    try:
        import uuid_utils.compat  # noqa: F401
    except ImportError:
        for name in [m for m in sys.modules if m == "uuid_utils" or m.startswith("uuid_utils.")]:
            del sys.modules[name]  # drop the half-imported real package
        pkg = types.ModuleType("uuid_utils")
        compat = types.ModuleType("uuid_utils.compat")
        compat.uuid7 = uuid7  # type: ignore[attr-defined]
        pkg.compat = compat  # type: ignore[attr-defined]
        pkg.uuid7 = uuid7  # type: ignore[attr-defined]
        sys.modules["uuid_utils"] = pkg
        sys.modules["uuid_utils.compat"] = compat
        return True
    return False


class MsgpackEncodeError(TypeError):
    pass


class MsgpackDecodeError(ValueError):
    pass


def _ormsgpack_stub() -> types.ModuleType:
    """The subset of ormsgpack that LangGraph's checkpoint serializer uses, on pure msgpack.

    LangGraph calls packb(obj, default=..., option=...), unpackb(data, ext_hook=..., option=...),
    Ext(tag, data), MsgpackEncodeError and a few OPT_* flags. Pure-Python msgpack calls
    `default` for datetimes, UUIDs, enums and dataclasses, matching ormsgpack's PASSTHROUGH
    options, and allows non-string map keys.
    """
    import msgpack  # falls back to its pure-Python implementation if the C module is blocked

    mod = types.ModuleType("ormsgpack")

    def packb(obj: Any, default: Any = None, option: int | None = None) -> bytes:
        try:
            return bytes(msgpack.packb(obj, default=default, use_bin_type=True, datetime=False))
        except (TypeError, ValueError, OverflowError) as exc:
            raise MsgpackEncodeError(str(exc)) from exc

    def unpackb(data: bytes, ext_hook: Any = None, option: int | None = None) -> Any:
        kwargs: dict[str, Any] = {"raw": False, "strict_map_key": False}
        if ext_hook is not None:
            kwargs["ext_hook"] = ext_hook
        try:
            return msgpack.unpackb(data, **kwargs)
        except (ValueError, msgpack.ExtraData) as exc:
            raise MsgpackDecodeError(str(exc)) from exc

    mod.packb = packb  # type: ignore[attr-defined]
    mod.unpackb = unpackb  # type: ignore[attr-defined]
    mod.Ext = msgpack.ExtType  # type: ignore[attr-defined]
    mod.MsgpackEncodeError = MsgpackEncodeError  # type: ignore[attr-defined]
    mod.MsgpackDecodeError = MsgpackDecodeError  # type: ignore[attr-defined]
    for i, name in enumerate(
        [
            "OPT_NON_STR_KEYS",
            "OPT_PASSTHROUGH_DATACLASS",
            "OPT_PASSTHROUGH_DATETIME",
            "OPT_PASSTHROUGH_ENUM",
            "OPT_PASSTHROUGH_UUID",
            "OPT_REPLACE_SURROGATES",
            "OPT_PASSTHROUGH_SUBCLASS",
            "OPT_PASSTHROUGH_TUPLE",
            "OPT_PASSTHROUGH_BIG_INT",
            "OPT_SERIALIZE_NUMPY",
            "OPT_SERIALIZE_PYDANTIC",
            "OPT_SORT_KEYS",
            "OPT_NAIVE_UTC",
            "OPT_UTC_Z",
            "OPT_OMIT_MICROSECONDS",
            "OPT_DATETIME_AS_TIMESTAMP_EXT",
        ]
    ):
        setattr(mod, name, 1 << i)
    return mod


def ensure_ormsgpack_importable() -> bool:
    """Return True if the pure-msgpack stand-in for ormsgpack was installed."""
    try:
        import ormsgpack  # noqa: F401
    except ImportError:
        for name in [m for m in sys.modules if m == "ormsgpack" or m.startswith("ormsgpack.")]:
            del sys.modules[name]
        sys.modules["ormsgpack"] = _ormsgpack_stub()
        return True
    return False


def apply_all() -> None:
    ensure_chromadb_importable()
    ensure_uuid_utils_importable()
    ensure_ormsgpack_importable()
