"""Agent Hub: the UI, run records and a model gateway in one process (see hub.py).

- gateway: the UI's API (/api/*) and the UI itself (/ui/). Talks to agents only through Agent Protocol v1
- modelgw: an OpenAI-compatible model gateway (/v1) for local servers and API keys
- hub: both in one process, with data in one folder
"""
