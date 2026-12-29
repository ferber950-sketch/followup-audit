"""Deterministic, side-effect-free follow-up audit."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from .models import Dataset, Message, InputError, as_utc, format_timestamp


@dataclass(frozen=True)
class Finding:
    kind: str
    thread_id: str
    reference_id: str
    opened_at: datetime
    due_at: datetime
    status: str
    pending_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind, "thread_id": self.thread_id,
            "reference_id": self.reference_id,
            "opened_at": format_timestamp(self.opened_at),
            "due_at": format_timestamp(self.due_at),
            "status": self.status, "pending_count": self.pending_count,
        }


@dataclass(frozen=True)
class Report:
    as_of: datetime
    reply_hours: float
    findings: tuple[Finding, ...]

    @property
    def overdue_count(self) -> int:
        return sum(f.status == "overdue" for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "as_of": format_timestamp(self.as_of),
            "reply_hours": self.reply_hours,
            "summary": {
                "open": len(self.findings),
                "overdue": self.overdue_count,
                "pending": len(self.findings) - self.overdue_count,
            },
            "findings": [finding.to_dict() for finding in self.findings],
        }


def audit(dataset: Dataset, *, as_of: datetime, reply_hours: float = 24,
          only_overdue: bool = False) -> Report:
    """Return one open reply finding per thread plus each open commitment.

    Reply deadlines use elapsed hours, beginning at the earliest currently
    unanswered inbound message. A resolving outbound event closes the entire
    pending reply group in that thread. Equal timestamps preserve input order.
    """
    now = as_utc(as_of)
    if isinstance(reply_hours, bool):
        raise InputError("reply_hours must be a finite positive number")
    try:
        hours = float(reply_hours)
        delay = timedelta(hours=hours)
    except (TypeError, ValueError, OverflowError):
        raise InputError("reply_hours must be a finite positive number") from None
    if delay <= timedelta(0):
        raise InputError("reply_hours must be a positive duration")

    findings: list[Finding] = []

    def add(kind: str, thread_id: str, reference_id: str, opened: datetime,
            due: datetime, count: int) -> None:
        status = "overdue" if due <= now else "pending"
        if not only_overdue or status == "overdue":
            findings.append(Finding(kind, thread_id, reference_id,
                                    opened, due, status, count))

    pending: dict[str, tuple[Message, int]] = {}
    for message in sorted(dataset.messages, key=lambda message: message.at):
        if message.at > now:
            break
        if message.direction == "inbound" and message.requires_reply:
            first, count = pending.get(message.thread_id, (message, 0))
            pending[message.thread_id] = (first, count + 1)
        elif message.direction == "outbound" and message.resolves_reply:
            pending.pop(message.thread_id, None)

    for thread, (first, count) in pending.items():
        try:
            due = first.at + delay
        except OverflowError:
            raise InputError("reply deadline is outside the supported date range") from None
        add("unanswered_reply", thread, first.id, first.at, due, count)

    for commitment in dataset.commitments:
        if commitment.created_at > now:
            continue
        if commitment.completed_at is not None and commitment.completed_at <= now:
            continue
        add("open_commitment", commitment.thread_id, commitment.id,
            commitment.created_at, commitment.due_at, 1)

    findings.sort(key=lambda f: (f.status != "overdue", f.due_at,
                                 f.kind, f.thread_id, f.reference_id))
    return Report(now, hours, tuple(findings))
