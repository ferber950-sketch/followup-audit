# Security and privacy

Version 0.1.0 is a pre-1.0 release. It is not a certified compliance product.

The core processes local, normalized metadata; it has no network code, telemetry,
AI service, database, or messaging permissions. It rejects unknown input fields.
Nonetheless, IDs and timestamps can themselves be sensitive or personal data.

## Reporting vulnerabilities

Use GitHub's private vulnerability reporting if the repository owner enables it.
Otherwise, open a public issue requesting a private channel without disclosing
details. Do not send live customer records or secrets. No response-time SLA is
promised by this early project.

Keep production exports and reports outside the repository. Pseudonymize source
identifiers before creating the input, restrict file permissions, and define an
appropriate retention policy. The project does not independently verify whether
an outbound message actually answered an incoming question or whether a promise
was fulfilled; audit findings must be reviewed.
