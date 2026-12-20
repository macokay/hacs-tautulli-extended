# Security

## Reporting a vulnerability

Please report privately: [open a private advisory](https://github.com/macokay/hacs-tautulli-extended/security/advisories/new). Do not open a public issue.

- Expect a first answer within 7 days.
- A confirmed vulnerability is fixed in a new release as soon as possible, normally within 30 days.
- Please keep the vulnerability private until the fix is released, or for 90 days at most. The disclosure is then published as a GitHub security advisory, with credit to you if you want it.

## Supported versions

Only the latest release receives fixes. The project is under development.

## Security model

- <!-- What does the integration talk to, over what, and does anything leave the local network? -->
- <!-- Which entities can change something, and which are disabled by default? -->
- The integration never logs passwords or tokens, and leaves them out of diagnostics.

## Supply chain

- <!-- List the dependencies outside Home Assistant, or state that there are none. -->
- Actions are pinned to commit SHAs and updated by Dependabot.
