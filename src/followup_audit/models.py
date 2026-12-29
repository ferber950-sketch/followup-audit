"""Input parsing and validated, immutable audit records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


class InputError(ValueError):
    """The input cannot be interpreted safely and unambiguously."""


def parse_timestamp(value: Any, field: str = "timestamp") -> datetime:
    if not isinstance(value, str) or "T" not in value:
        raise InputError(f"{field}: expected ISO 8601 date-time with a UTC offset")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise InputError(f"{field}: invalid ISO 8601 date-time") from None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise InputError(f"{field}: UTC offset is required")
    try:
        return dt.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        raise InputError(f"{field}: timestamp is outside the supported UTC range") from None


def as_utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise InputError("as_of must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def format_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise InputError(f"{field}: expected a nonempty printable string")
    return value


def _boolean(obj: dict[str, Any], key: str, default: bool) -> bool:
    val = obj.get(key, default)
    if type(val) is not bool:
        raise InputError(f"{key}: expected a boolean")
    return val


def _object(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError(f"{field}: expected an object")
    return value


def _only_fields(obj: dict[str, Any], allowed: set[str], context: str) -> None:
    if set(obj) - allowed:
        raise InputError(f"{context}: unknown field(s); normalize records before auditing")


@dataclass(frozen=True)
class Message:
    """A message's metadata, without its content."""
    id: str
    thread_id: str
    at: datetime
    direction: str
    requires_reply: bool
    resolves_reply: bool

    @classmethod
    def from_dict(cls, value: Any) -> Message:
        obj = _object(value, "message")
        _only_fields(obj, {"id", "thread_id", "at", "direction",
                            "requires_reply", "resolves_reply"}, "message")
        direction = obj.get("direction")
        if direction not in ("inbound", "outbound"):
            raise InputError("direction: expected inbound or outbound")
        requires = _boolean(obj, "requires_reply", direction == "inbound")
        resolves = _boolean(obj, "resolves_reply", direction == "outbound")
        if direction == "inbound" and resolves:
            raise InputError("inbound messages cannot resolve a reply")
        if direction == "outbound" and requires:
            raise InputError("outbound messages cannot require a reply")
        return cls(_identifier(obj.get("id"), "id"),
                   _identifier(obj.get("thread_id"), "thread_id"),
                   parse_timestamp(obj.get("at"), "at"), direction, requires, resolves)


@dataclass(frozen=True)
class Commitment:
    """An explicitly recorded promise with a due date."""
    id: str
    thread_id: str
    created_at: datetime
    due_at: datetime
    completed_at: datetime | None

    @classmethod
    def from_dict(cls, value: Any) -> Commitment:
        obj = _object(value, "commitment")
        _only_fields(obj, {"id", "thread_id", "created_at", "due_at",
                            "completed_at"}, "commitment")
        created = parse_timestamp(obj.get("created_at"), "created_at")
        due = parse_timestamp(obj.get("due_at"), "due_at")
        raw_completed = obj.get("completed_at")
        completed = (None if raw_completed is None
                     else parse_timestamp(raw_completed, "completed_at"))
        if due < created:
            raise InputError("due_at cannot precede created_at")
        if completed is not None and completed < created:
            raise InputError("completed_at cannot precede created_at")
        return cls(_identifier(obj.get("id"), "id"),
                   _identifier(obj.get("thread_id"), "thread_id"),
                   created, due, completed)


@dataclass(frozen=True)
class Dataset:
    messages: tuple[Message, ...]
    commitments: tuple[Commitment, ...]

    @classmethod
    def from_dict(cls, value: Any) -> Dataset:
        obj = _object(value, "dataset")
        _only_fields(obj, {"version", "messages", "commitments"}, "dataset")
        if type(obj.get("version")) is not int or obj["version"] != 1:
            raise InputError("version: expected 1")
        records = []
        for key, model in (("messages", Message), ("commitments", Commitment)):
            items = obj.get(key, [])
            if not isinstance(items, list):
                raise InputError(f"{key}: expected an array")
            parsed = []
            seen = set()
            for index, item in enumerate(items):
                try:
                    record = model.from_dict(item)
                    if record.id in seen:
                        raise InputError("duplicate id")
                    seen.add(record.id)
                except InputError as exc:
                    raise InputError(f"{key}[{index}]: {exc}") from None
                parsed.append(record)
            records.append(tuple(parsed))
        return cls(*records)
