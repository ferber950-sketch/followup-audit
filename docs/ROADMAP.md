# Roadmap

The repository starts with a working, narrow core rather than promising unsupported integrations.

| Milestone | Scope |
|---|---|
| 0.1.x | Stabilize data contract and accept real-world feedback using synthetic fixtures. |
| 0.2 | Optional CSV adapter and configurable reply policy (including business hours). |
| 0.3 | Reference adapters for user-authorized messaging and CRM exports. |
| 0.4 | Optional persistent deduplication and acknowledgement workflow. |
| 1.0 | Stable public API, backward compatibility policy, mature documentation. |

Ideas are proposals, not implemented features. Integrations should be opt-in,
local-first, and separate from the core. No automatic customer messaging is planned
for the audit engine itself.
