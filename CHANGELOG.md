# Changelog

This file follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Version numbers start with the first release.

## Unreleased

### Fixed
- Spending limits: when a request sets no output cap, the hub now sends the model's `max_tokens` (the cap it reserved for) upstream, so a call can no longer produce more than was reserved
- Deleting a run: if the model gateway could not delete the run's model call log (refused, timed out or unreachable), the deletion was still treated as done and the log stayed behind. The hub now records the pending deletion, retries it at start-up and every 30 seconds, and the UI tells you it is still pending
- SDK: a run restored after a restart now follows the last pause or resume. Before, a run paused when its progress was saved and then resumed came back paused (and one paused after the save came back running)
- A report saved on a later retry now reaches a screen that already has the run open ("saved" is shown). The event stream stays open until the save succeeds, also after a hub restart

### Security
- Desktop app: a hub address saved by an older version is checked again at start-up. A plain `http://` address of another computer is not used and its key is not read; the connect dialog opens instead
- Desktop app: another computer's hub must be reached over `https://` (plain `http://` only for localhost), an address without a scheme gets `https://` unless it is local, and the connection check does not follow redirects, so the key is only sent to the address that was typed

### Fixed
- `uv run agent-hub --examples` could not load the example agents (`No module named 'examples'`)
- README: Echo needs a model; it does not echo before one is set up

## 0.1.0-beta.1 — 2026-12-27

The first pre-release.

### Added
- Hub with the agent gateway (`/api`, `/ui`), the model gateway (`/v1`) and run records
- Agent Protocol v1 (HTTP + SSE), JSON Schemas, the Python SDK and examples (echo, panels, plugin)
- Panels (tables, lists, trees, graphs, metrics, progress, images, markdown) and sandboxed plugins
- Model setup from the UI: paste an API key and pick a model; prices filled in automatically
- `HUB_TRUST_PROXY_LOGIN` for a private GitHub Codespaces port
- Agent menu above the chat, cost ring per run, simpler settings
- Plugin frames that work behind a login proxy (code and images are handed over by the UI)

### Changed
- Spending limits hold: each priced call reserves its worst-case cost before it is sent, and near the limit the output
  cap shrinks to what is left
