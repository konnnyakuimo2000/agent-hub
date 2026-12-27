# Data and privacy

Agent Hub runs on your own machine or server. It sends nothing to the authors.

## Where data goes

| Data | Sent to | When |
|---|---|---|
| Requests, and whatever your agents send to `/v1` (prompts, page text, images) | The model you chose: a commercial API (Anthropic, OpenAI, Google, OpenRouter) or your own OpenAI-compatible server | Every model call. External models are marked with a globe next to the model name |
| Requests and attached files | The agents you registered | When you send a request to that agent |
| Image and icon URLs that plugins show | The site that hosts them (fetched by the hub, so the plugin frame never gets your key) | When a view shows them |
| Nothing secret (no key is sent) | OpenRouter's public model list, to fill in prices and capabilities | When an API key is checked. `MODEL_PRICE_LOOKUP=off` turns it off |

The hub never switches to another model on its own, and never treats a model with an unknown price as free.

## Where data stays

Everything stays in the data folder (`--data` / `HUB_DATA`, default `./hub-data`):

- run records: requests, events, reports, files, and the full text of model calls
- model API keys (readable only by the owner; the UI only ever sees the last 4 characters)
- spend records for the spending limits

Deleting a run in the UI deletes its records and model call log. If the model gateway cannot be reached or refuses, the UI says so and the hub keeps retrying the call log deletion (at start-up and every 30 seconds) until the gateway confirms it. Removing a key in Settings › Models deletes the key.
The browser keeps the UI settings and, if you entered one, the hub key (`AGENT_API_KEY`) in local storage.
