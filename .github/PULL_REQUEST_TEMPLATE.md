## What and why

## How I checked

- [ ] `uv run python -m pytest -q`
- [ ] UI changes: `cd ui && npx vitest run && npx svelte-check --threshold error && npx playwright test`

## Checklist

- [ ] No keys, `.env`, run records or internal hostnames
- [ ] Protocol changes stay compatible with existing agents (or the PR says what breaks)
