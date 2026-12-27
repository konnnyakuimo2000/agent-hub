# Security policy

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's **Security › Report a vulnerability** (private reporting) instead.
It helps to include:

- the commit you tested and how you ran the hub (`uv run agent-hub`, Docker, behind a proxy, inside Research-Agent)
- steps to reproduce, what happened and what you expected
- the impact (for example: keys can be read, someone else can run agents or spend on your models)

**Never paste API keys, `.env` files, `hub-data/` contents or run records.** If you pasted a key by mistake, revoke it
at the provider and create a new one.

## Supported versions

Only the latest release (currently `v0.1.0-beta.1`, a pre-release) and `main` are supported.

## Running the hub safely

- The hub has no key by default. Keep it on `127.0.0.1` (the default for `agent-hub`, and `-p 127.0.0.1:8100:8100` for
  Docker) unless you set `AGENT_API_KEY`.
- Before exposing it to other machines, set `AGENT_API_KEY` and put HTTPS in front of it.
- Set `HUB_TRUST_PROXY_LOGIN` only behind a proxy that already makes people log in (a **private** GitHub Codespaces port).
- Model API keys stay in the hub's data folder; agents call `/v1` and never hold them. See [PRIVACY.md](PRIVACY.md).
