"""protocol/ の JSON Schema: 例のエージェントの名乗りとイベントが、配っている形に合う。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from examples import echo_agent, panels_agent
from examples.plugin_agent import agent as plugin_agent
from tests.helpers import wait_for

ROOT = Path(__file__).resolve().parents[1] / "protocol"
SCHEMAS = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in ROOT.glob("*.schema.json")}
REFS = Registry().with_resources([(name, Resource.from_contents(s)) for name, s in SCHEMAS.items()])


def validator(name: str) -> Draft202012Validator:
    Draft202012Validator.check_schema(SCHEMAS[name])
    return Draft202012Validator(SCHEMAS[name], registry=REFS)


AGENTS = [lambda: echo_agent.create_app(key=""), lambda: panels_agent.create_app(key=""),
          lambda: plugin_agent.create_app(key="", delay=0)]


@pytest.mark.parametrize("make", AGENTS)
def test_the_examples_follow_the_schemas(make):
    agent = TestClient(make())
    manifest = agent.get("/agent/v1/manifest").json()
    validator("manifest.schema.json").validate(manifest)
    settings = {"delay": 0} if manifest["id"] == "panels-demo" else {}
    run = agent.post("/agent/v1/runs", json={"input": {"text": "count to 2"}, "settings": settings}).json()
    assert wait_for(lambda: agent.get(f"/agent/v1/runs/{run['run_id']}").json()["status"] == "done")
    body = agent.get(f"/agent/v1/runs/{run['run_id']}/events").text
    envs = [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: {\"v\"")]
    assert envs and envs[-1]["type"] == "run.end"
    check = validator("envelope.schema.json")
    for env in envs:
        check.validate(env)


def test_the_schemas_refuse_wrong_shapes():
    assert not validator("panel.schema.json").is_valid({"id": "x", "widget": "chart"})
    assert not validator("envelope.schema.json").is_valid({"v": 1, "seq": 1, "t": 0, "type": "tick", "data": {}})
    assert validator("envelope.schema.json").is_valid({"v": 1, "seq": 1, "t": 0, "type": "demo/v1:tick", "data": {}})
    assert not validator("manifest.schema.json").is_valid({"id": "x", "name": "x", "version": "1", "protocol": "1"})
