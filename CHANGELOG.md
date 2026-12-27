# Changelog

This file follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Version numbers start with the first release.

## Unreleased

No release has been tagged yet. Highlights of `main`:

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
