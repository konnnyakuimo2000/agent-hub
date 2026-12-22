"""モデルの窓口（model-gateway。三層の第 3 層。docs/protocol.md 章）。

    uv run uvicorn --factory agenthub.modelgw.app:create_app --port 8103

- registry: モデルの一覧（config/models.toml）
- app: OpenAI 互換の API。どのモデルに送るか、やり直し、モデルごとの同時実行の上限、使用量
"""
