# Contributing

Bug reports, ideas and pull requests are welcome.

## Issues

- Use the bug report or feature request form.
- **Never paste API keys, `.env` files, `hub-data/` or run records.** Paste only what is needed, with secrets removed.
- Report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md).

## Setup

```sh
git clone https://github.com/konnnyakuimo2000/agent-hub.git
cd agent-hub
uv sync --all-packages
cd ui && npm ci && npm run build
```

Node.js 20.19+ or 22.12+ (CI uses 22).

## Tests

```sh
uv run python -m pytest -q          # hub and SDK (also checks the relative links in the Markdown files)
cd ui
npx vitest run                      # UI unit tests
npx svelte-check --threshold error
npx playwright test                 # UI end-to-end tests (mocked API)
```

## Rules

- Do not delete or weaken existing tests. When behaviour changes on purpose, update the expectation and say why in the PR.
- Tests never call paid APIs; models and agents are faked.
- Changes to the protocol (`docs/protocol.md`, `protocol/`) must stay compatible with existing agents, or say clearly
  what breaks.
- Do not commit keys, internal hostnames or personal data.

## Pull requests

- One purpose per PR.
- Say what changed, why, and how you checked it. For UI changes, before/after screenshots help.

Contributions are released under the [Apache License 2.0](LICENSE).
