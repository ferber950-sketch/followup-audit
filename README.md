# Followup Audit

**Find unanswered conversations and overdue promises before they fall through the cracks.**

Followup Audit is a local-first Python library and command-line tool for auditing
normalized message metadata and explicit commitments in customer support,
CRM workflows, and small teams. No API keys, hosted services or message content
are required.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Runtime dependencies](https://img.shields.io/badge/runtime%20dependencies-0-green)

## The problem

A customer sends a question. An automatic acknowledgement arrives, but nobody
actually answers. Separately, a colleague promises to send a document and the
deadline passes. In a busy inbox, both failures are easy to miss.

Followup Audit turns metadata into a reproducible work queue:

| Input | Audit rule | Finding |
|---|---|---|
| Inbound message requiring a reply | No resolving outbound message in the same thread | Unanswered reply |
| Explicit recorded commitment | Completion has not been recorded by its due date | Open commitment |
| Automatic acknowledgement | Marked as non-resolving | Existing reply stays open |

Each finding is classified as pending or overdue, sorted by urgency, and linked
to an opaque source reference. The tool does not send messages automatically.

## Quick start

Requires Python 3.10 or later. From the repository directory:

```bash
python -m pip install .
followup-audit examples/demo.json --as-of 2026-12-29T12:00:00Z
```

No-install demo (Linux/macOS):

```bash
PYTHONPATH=src python -m followup_audit examples/demo.json --as-of 2026-12-29T12:00:00Z
```

On PowerShell, run `$env:PYTHONPATH = "src"` first, then use
`python -m followup_audit` with the same arguments.

Example output (all data is fictional):

```text
Audit as of 2026-12-29T12:00:00Z
Open: 4 | Overdue: 2
OVERDUE  unanswered_reply  due=2026-12-27T09:00:00Z thread="case-001" ref="m1" count=2
OVERDUE  open_commitment   due=2026-12-28T16:00:00Z thread="case-002" ref="c1" count=1
PENDING  unanswered_reply  due=2026-12-30T10:00:00Z thread="case-003" ref="m6" count=1
PENDING  open_commitment   due=2026-12-30T16:00:00Z thread="case-005" ref="c2" count=1
```

Machine-readable overdue findings and monitoring exit code:

```bash
followup-audit data/inbox.local.json --reply-hours 48 --only-overdue --format json --fail-on-overdue
```

Exit codes: **0** = audit succeeded; **2** = invalid arguments or dataset;
**3** = overdue items exist and `--fail-on-overdue` was supplied.
Without that flag, a successful audit returns 0 even when it finds overdue items.

## Data contract

The dataset is a UTF-8 JSON object with `version: 1` and optional
`messages` and `commitments` arrays. Use opaque, pseudonymized IDs.
The [full demonstration](examples/demo.json) and
[JSON Schema](docs/schema.json) provide starting points for adapters.

```json
{
  "version": 1,
  "messages": [
    {
      "id": "m1",
      "thread_id": "case-001",
      "at": "2026-12-28T09:00:00Z",
      "direction": "inbound"
    },
    {
      "id": "m2",
      "thread_id": "case-001",
      "at": "2026-12-28T09:01:00Z",
      "direction": "outbound",
      "resolves_reply": false
    }
  ],
  "commitments": [
    {
      "id": "c1",
      "thread_id": "case-001",
      "created_at": "2026-12-28T09:00:00Z",
      "due_at": "2026-12-29T09:00:00Z"
    }
  ]
}
```

| Message field | Meaning |
|---|---|
| `id` | Unique message identifier within the dataset |
| `thread_id` | Shared identifier for a conversation |
| `at` | ISO 8601 timestamp with timezone offset |
| `direction` | `inbound` or `outbound` relative to the team |
| `requires_reply` | Defaults to true for inbound, false otherwise |
| `resolves_reply` | Defaults to true for outbound, false otherwise; set false for automated or intermediate acknowledgements |

A commitment has a unique `id`, a `thread_id`, a `created_at`, a
`due_at` and an optional `completed_at` (null when open). The completion
date must represent actual fulfilment, not the moment a message was read.

### Audit semantics

- A thread has at most one unresolved reply finding containing the earliest
  unanswered message and the number of reply-requiring messages in that group.
- Its deadline is the first unanswered message timestamp plus `--reply-hours`
  (default 24 elapsed hours, not business hours).
- A resolving outbound message clears the pending reply group in its thread.
  Inbound messages not requiring a reply do not create or close findings.
- Commitments are independent: answering a message does not fulfil a commitment.
- A deadline equal to the audit timestamp is overdue. Future messages, future
  commitments and future completions are ignored in historical audits.
- Timestamps are normalized to UTC. Input order breaks timestamp ties; adapters
  should preserve source ordering for simultaneous events.
- Invalid input, duplicate IDs and unknown fields are rejected, not silently skipped.
  Some semantic constraints (uniqueness, temporal ordering, printable IDs) are
  enforced by the Python parser rather than the JSON Schema.
- `--only-overdue` filters both findings and the reported counts.

## Python API

```python
import json
from pathlib import Path
from followup_audit import Dataset, audit, parse_timestamp

dataset = Dataset.from_dict(json.loads(Path("examples/demo.json").read_text()))
report = audit(
    dataset,
    as_of=parse_timestamp("2026-12-29T12:00:00Z"),
    reply_hours=24,
)
for finding in report.findings:
    print(finding.kind, finding.reference_id, finding.status)
```

`Dataset.from_dict` is the supported validation entry point for normalized data.
`Report.to_dict()` produces the versioned JSON result, including `summary`,
`as_of` and `findings`. Core logic is deterministic for the same dataset,
reply window, and audit timestamp.

## Architecture and integration

```text
Authorized CRM or messaging export
        |
        v
Your adapter: normalize + pseudonymize metadata
        |
        v
Dataset v1 -> deterministic audit engine
        |
        +--> JSON -> dashboard / workflow / monitoring
        +--> readable review queue
```

A CRM can call the Python API directly or run the CLI as a scheduled job.
An adapter must maintain stable thread and event IDs, identify inbound direction
and distinguish actual replies from automated acknowledgements. Source-specific
connectors are **not included** yet. No WhatsApp, email, or CRM account is accessed
by this package.

## Privacy and limitations

Followup Audit has no network access code, telemetry, database, external AI,
or third-party Python runtime dependencies. It does not need message bodies.
The parser rejects unknown fields to reduce inadvertent data exposure.

IDs and timestamps can still identify people. Use pseudonymized identifiers,
keep exports and reports out of Git, and apply your organization's access and
retention rules. Local processing does not by itself establish legal compliance.

**This is an early, rule-based audit tool, not a guarantee of response quality.**
It cannot infer whether a message was meaningfully answered or whether a promise
was fulfilled; the integration must provide those facts. Deadlines are elapsed
hours; weekends, holidays, multi-agent assignment, delivery failures and
partial replies are not automatically modeled. An incomplete export can produce
misleading findings. Use the results as a human review queue.

## Development

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

- [Contribution guide](CONTRIBUTING.md)
- [Security and privacy](SECURITY.md)
- [Roadmap](docs/ROADMAP.md)
- [Changelog](CHANGELOG.md)

## License

MIT. See [LICENSE](LICENSE).
