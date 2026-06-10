# Security Policy

## Reporting a vulnerability

Please report vulnerabilities privately via
[GitHub Security Advisories](https://github.com/okssusucha/agent-warden/security/advisories/new)
rather than opening a public issue.

## Threat model notes

- **Tools run with your process's privileges.** agent-warden gates *which*
  tools run and *when*, but a tool's body is arbitrary Python you wrote.
  Treat your tools file like production code: least privilege, input
  validation, no shell-injection-prone constructions.
- **Policies are the security boundary.** `forbidden_tools` and
  `require_approval` are enforced before execution; anything not covered by
  policy runs unattended. Prefer `allowed_tools` allowlists for agents that
  touch real systems.
- **The model is untrusted input.** Prompt-injected models may request
  arbitrary tool calls — that is exactly why the gate exists. Do not relax
  the gate based on model output.
- **Run state contains task content.** `.warden/runs/*.json` stores
  transcripts and tool results in plain text; protect the directory
  accordingly and don't commit it (the default `.gitignore` excludes it).
