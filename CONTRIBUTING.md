# Contributing

Contributions are welcome. Use issues for substantive proposals before large changes.

## Local development

- Python 3.10 or later.
- Install: `python -m pip install -e .`
- Test: `python -m unittest discover -s tests -v`
- Demo: `followup-audit examples/demo.json --as-of 2026-12-29T12:00:00Z`

Use small, focused pull requests. Add tests for changed behavior; document input or
output schema changes. The core stays independent of network services and runtime
dependencies unless a compelling reason is discussed.

**Never submit real customer names, phone numbers, message content, unique live
identifiers, credentials or exports.** Reproduce problems with synthetic data.
Use accessible, constructive communication and respect other contributors.

## Good first contributions

- Add fixtures for edge cases involving multiple threads.
- Improve JSON Schema validation examples.
- Propose a CSV-to-v1 adapter with safe identifier handling.
- Design an explicit business-hours calendar policy without changing the default
  elapsed-hour semantics.
- Write an integration example that uses synthetic CRM records.
