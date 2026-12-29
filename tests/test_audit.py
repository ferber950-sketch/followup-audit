import unittest
from datetime import datetime, timezone

from followup_audit import Dataset, InputError, audit, parse_timestamp

NOW = parse_timestamp("2026-12-29T12:00:00Z")


def inbound(id="m1", thread="t1", at="2026-12-28T11:00:00Z", **extra):
    return {"id": id, "thread_id": thread, "direction": "inbound", "at": at, **extra}


def outbound(id="o1", thread="t1", at="2026-12-28T12:00:00Z", **extra):
    return {"id": id, "thread_id": thread, "direction": "outbound", "at": at, **extra}


def promise(id="c1", thread="t1", **extra):
    return {"id": id, "thread_id": thread, "created_at": "2026-12-27T12:00:00Z",
            "due_at": "2026-12-28T12:00:00Z", **extra}


def run(messages=(), commitments=(), **kwargs):
    data = Dataset.from_dict({"version": 1, "messages": list(messages),
                              "commitments": list(commitments)})
    return audit(data, as_of=NOW, **kwargs)


class AuditTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(run().findings, ())
        self.assertEqual(run().to_dict()["summary"], {"open": 0, "overdue": 0, "pending": 0})

    def test_overdue_reply(self):
        result = run([inbound()])
        self.assertEqual(result.overdue_count, 1)
        self.assertEqual(result.findings[0].reference_id, "m1")

    def test_exact_deadline_is_overdue(self):
        self.assertEqual(run([inbound(at="2026-12-28T12:00:00Z")]).overdue_count, 1)

    def test_pending(self):
        self.assertEqual(run([inbound(at="2026-12-29T11:00:00Z")]).findings[0].status, "pending")

    def test_multiple_inbound_do_not_reset_deadline(self):
        f = run([inbound(), inbound("m2", at="2026-12-29T11:00:00Z")]).findings[0]
        self.assertEqual((f.reference_id, f.pending_count, f.status), ("m1", 2, "overdue"))

    def test_resolved(self):
        self.assertEqual(run([inbound(), outbound()]).findings, ())

    def test_automatic_ack_does_not_resolve(self):
        self.assertEqual(run([inbound(), outbound(resolves_reply=False)]).overdue_count, 1)

    def test_inbound_no_reply(self):
        self.assertEqual(run([inbound(requires_reply=False)]).findings, ())

    def test_resolution_thread_isolation(self):
        self.assertEqual(run([inbound(), outbound(thread="t2")]).overdue_count, 1)

    def test_new_message_reopens_thread(self):
        f = run([inbound(), outbound(), inbound("m2", at="2026-12-29T11:00:00Z")]).findings[0]
        self.assertEqual((f.reference_id, f.pending_count, f.status), ("m2", 1, "pending"))

    def test_unsorted_input(self):
        self.assertEqual(run([outbound(), inbound()]).findings, ())

    def test_tied_timestamp_input_order(self):
        ack = outbound(at="2026-12-28T11:00:00Z")
        self.assertEqual(run([inbound(), ack]).findings, ())
        self.assertEqual(run([ack, inbound()]).overdue_count, 1)

    def test_timezone_normalized(self):
        f = run([inbound(at="2026-12-28T13:00:00+02:00")]).findings[0]
        self.assertEqual(f.to_dict()["opened_at"], "2026-12-28T11:00:00Z")

    def test_future_outbound_does_not_resolve(self):
        self.assertEqual(run([inbound(), outbound(at="2026-12-29T13:00:00Z")]).overdue_count, 1)

    def test_future_inbound_ignored(self):
        self.assertEqual(run([inbound(at="2026-12-29T13:00:00Z")]).findings, ())

    def test_commitment_independent_of_reply(self):
        f = run([inbound(), outbound()], [promise()]).findings[0]
        self.assertEqual(f.kind, "open_commitment")

    def test_completed_commitment(self):
        self.assertEqual(run(commitments=[promise(completed_at="2026-12-29T12:00:00Z")]).findings, ())

    def test_future_completion_does_not_close_historical_audit(self):
        self.assertEqual(run(commitments=[promise(completed_at="2026-12-30T12:00:00Z")]).overdue_count, 1)

    def test_future_created_commitment_ignored(self):
        c = dict(promise(), created_at="2026-12-30T12:00:00Z", due_at="2026-12-31T12:00:00Z")
        self.assertEqual(run(commitments=[c]).findings, ())

    def test_pending_commitments_filter(self):
        c = dict(promise(), due_at="2026-12-30T12:00:00Z")
        self.assertEqual(run(commitments=[c]).findings[0].status, "pending")
        self.assertEqual(run(commitments=[c], only_overdue=True).findings, ())

    def test_custom_reply_window(self):
        self.assertEqual(run([inbound()], reply_hours=48).overdue_count, 0)
        self.assertEqual(run([inbound()], reply_hours=1).overdue_count, 1)

    def test_invalid_reply_window(self):
        for hours in (0, -1, "x", float("nan"), float("inf"), True, 1e100):
            with self.subTest(hours=hours), self.assertRaises(InputError):
                run(reply_hours=hours)

    def test_naive_as_of_rejected(self):
        with self.assertRaises(InputError):
            audit(Dataset.from_dict({"version": 1}), as_of=datetime(2026, 12, 29))

    def test_duplicate_ids(self):
        with self.assertRaisesRegex(InputError, "duplicate id"):
            run([inbound(), inbound()])

    def test_invalid_timestamp(self):
        for value in ("2026-12-29T12:00:00", "bad", "2026-12-29"):
            with self.subTest(value=value), self.assertRaises(InputError):
                run([inbound(at=value)])

    def test_unknown_field_prevents_accidental_message_body(self):
        with self.assertRaisesRegex(InputError, "unknown field"):
            run([inbound(body="not needed")])

    def test_wrong_boolean_rejected(self):
        with self.assertRaises(InputError):
            run([inbound(requires_reply="false")])

    def test_invalid_direction(self):
        with self.assertRaises(InputError):
            run([dict(inbound(), direction="sideways")])

    def test_wrong_direction_flags(self):
        for m in (inbound(resolves_reply=True), outbound(requires_reply=True)):
            with self.assertRaises(InputError):
                run([m])

    def test_due_precedes_creation(self):
        with self.assertRaises(InputError):
            run(commitments=[dict(promise(), due_at="2026-12-26T12:00:00Z")])

    def test_wrong_schema_version(self):
        for version in (True, 2, "1"):
            with self.assertRaises(InputError):
                Dataset.from_dict({"version": version})

    def test_nonprintable_id_rejected(self):
        with self.assertRaises(InputError):
            run([inbound(id="m\n1")])

    def test_order_overdue_then_pending(self):
        c = dict(promise(), due_at="2026-12-30T12:00:00Z")
        report = run([inbound()], [c])
        self.assertEqual([f.status for f in report.findings], ["overdue", "pending"])

    def test_report_contains_no_body_or_private_fields(self):
        result = run([inbound()]).to_dict()
        self.assertEqual(set(result["findings"][0]), {"kind", "thread_id", "reference_id",
            "opened_at", "due_at", "status", "pending_count"})
