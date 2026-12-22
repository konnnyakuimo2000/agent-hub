"""Hub settings. Values come from the environment (and a .env file in the working directory, if there is one).

Paths that are not set default to the working directory: runs/ for run records and keys, config/ for
agents.toml and models.toml. (A deployment usually sets HUB_DATA, AGENTS_CONFIG and MODELS_CONFIG instead.)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))

# Some public APIs (Wikimedia and others) ask clients to say who they are
USER_AGENT = os.getenv("HUB_USER_AGENT", "AgentHub/0.1 (+https://github.com/konnnyakuimo2000/agent-hub)")


def home() -> Path:
    """The folder relative paths start from (the working directory)."""
    return Path.cwd()


@dataclass(frozen=True)
class Settings:
    """How to call one model (OpenAI-compatible)."""
    llm_base_url: str
    llm_model: str
    llm_api_key: str
    searxng_url: str = ""          # kept for agents that pass it along; the hub does not use it
    llm_timeout: float = 300.0
    llm_gateway: bool = False      # True: llm_base_url is a model gateway
