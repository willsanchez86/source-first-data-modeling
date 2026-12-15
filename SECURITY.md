# Security and responsible use

SFDM is a local, single-operator tool. It is not a hardened server, a credential vault, a compliance certification service, or a tamper-proof evidence ledger. Do not expose its fetch or file operations as remote endpoints. Run it only on authorized inputs and trust the local operator and filesystem. It does not automatically execute source text or call LLMs.

Raw captures and derived artifacts may contain confidential data, personal information, tokens or sensitive field names. Keep the entire workspace in access-controlled storage outside public Git, use appropriate retention/deletion policies, and share only authorized excerpts. The built-in GET is for explicit trusted public HTTPS URLs; no credential handling, crawler, SSRF protection or automatic rate limiting. Source text is untrusted when used in LLM prompts. See [evaluation security](docs/evaluations.md#data-and-security).

Local SHA-256 bindings help detect accidental changes; they do not prove source authenticity, reviewer identity or protection against an attacker who can rewrite files and approvals. Reviewers must verify provenance and actual evidence. Treat source files and review packets as untrusted; avoid running code contained in payloads or opening generated data in unsafe contexts.

## Reporting a vulnerability

Do not post secrets or exploit details in public issues. Before publishing, maintainers should enable private vulnerability reporting in the repository and specify a monitored security contact. Use the repository's private vulnerability reporting channel when available; otherwise contact the maintainer privately. Include the version, impact, minimal synthetic reproduction and mitigation suggestions. No response-time SLA or bug bounty is established.
