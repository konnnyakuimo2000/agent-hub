"""Web API の鍵（画面の 設定 › API キー から入力する）。

- 鍵の形から提供元を判別する（Anthropic・OpenAI・Google Gemini・OpenRouter）。判別しただけでは使わず、その提供元の
  モデル一覧 API に鍵を送って、受け付けられるか確かめる（やり直さない。PROBE_SECONDS で打ち切る）
- 確かめた後、利用者が選んだモデルだけを窓口に足す。能力（画像・JSON スキーマ）と値段は、分かるものは一覧 API や
  既知の値（PRICE_HINTS）、OpenRouter の公開の一覧（鍵なしで読める。鍵は送らない。PublicPrices）から埋める。
  どこにも値段がなければ、利用者が値段を入れるか、「値段なしで使う」（unpriced。費用を数えられず、上限で止まらない
  ことを了承する）を選ぶ。値段のない外部のモデルを、黙って無料として扱うことはしない
- 一覧の中から、おすすめ（recommended。新しく、値段が分かり、JSON スキーマに沿えるもの）を数個選んで印を付ける
- 鍵は窓口だけが持つ（MODEL_KEYS_FILE。既定は runs/.secrets/model_keys.json。git の外）。画面には末尾 4 文字だけを返す
- 前は config/models.toml に Claude だけを書き、鍵がないと「ANTHROPIC_API_KEY が設定されていません」と出していた
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from pathlib import Path

import httpx

from agenthub.modelgw.registry import ModelSpec

log = logging.getLogger(__name__)

PROBE_SECONDS = 10.0
# 値段と能力を調べる公開の一覧（鍵なしで読める）。0 か空なら調べない（MODEL_PRICE_LOOKUP=off でも止まる）
PUBLIC_MODELS_URL = "https://openrouter.ai/api/v1/models"
PUBLIC_CACHE_SECONDS = 6 * 3600
RECOMMEND = 3
CAPABILITIES = ("json_schema", "vision")

# 提供元。provider は窓口の送り方（"anthropic" = Claude の変換、"openai" = OpenAI 互換）
PROVIDERS: dict[str, dict] = {
    "anthropic": {"title": "Anthropic（Claude）", "provider": "anthropic", "base_url": "",
                  "models_url": "https://api.anthropic.com/v1/models"},
    "openai": {"title": "OpenAI", "provider": "openai", "base_url": "https://api.openai.com/v1"},
    "gemini": {"title": "Google Gemini", "provider": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
    "openrouter": {"title": "OpenRouter", "provider": "openai", "base_url": "https://openrouter.ai/api/v1"},
    # ローカルのサーバー（Ollama・LM Studio・llama.cpp・vLLM など OpenAI 互換の URL）。接続先は項目ごとに持つ。外部に送らない
    "local": {"title": "Local", "provider": "openai", "base_url": ""},
}
# 鍵の頭の形（長いものから見る。sk-ant- と sk-or- は sk- より先）
PREFIXES = (("sk-ant-", "anthropic"), ("sk-or-", "openrouter"), ("AIza", "gemini"), ("sk-", "openai"))
# 会話に使えないモデル（埋め込み・音声・画像生成など）は一覧から外す
NOT_CHAT = re.compile(r"embed|tts|whisper|dall-e|moderation|transcribe|realtime|audio|imagen|veo|aqa|"
                      r"image-gen|gpt-image|davinci|babbage|computer-use|-search", re.I)
# 既知の値段（100 万トークンあたりのドル。Anthropic の公表値、2026-11 時点）。一覧 API が値段を返さない提供元で使う。
# ここにないモデルは公開の一覧（PublicPrices）で調べる。キャッシュの読み取りを書いていないものは入力の 1 割で数える
PRICE_HINTS = {
    "claude-fable-5-2": {"input_per_mtok": 8.0, "output_per_mtok": 40.0, "cache_read_per_mtok": 0.20},
    "claude-fable-5-1": {"input_per_mtok": 10.0, "output_per_mtok": 50.0},
    "claude-fable-5": {"input_per_mtok": 10.0, "output_per_mtok": 50.0},
    "claude-opus-5-5": {"input_per_mtok": 4.0, "output_per_mtok": 20.0, "cache_read_per_mtok": 0.20},
    "claude-opus-5": {"input_per_mtok": 5.0, "output_per_mtok": 25.0},
    "claude-opus-4-8": {"input_per_mtok": 5.0, "output_per_mtok": 25.0},
    "claude-opus-4-7": {"input_per_mtok": 5.0, "output_per_mtok": 25.0},
    "claude-opus-4-6": {"input_per_mtok": 5.0, "output_per_mtok": 25.0},
    "claude-sonnet-5-5": {"input_per_mtok": 2.0, "output_per_mtok": 10.0, "cache_read_per_mtok": 0.10},
    "claude-sonnet-5": {"input_per_mtok": 2.0, "output_per_mtok": 10.0},
    "claude-sonnet-4-6": {"input_per_mtok": 3.0, "output_per_mtok": 15.0},
    "claude-haiku-5-5": {"input_per_mtok": 0.10, "output_per_mtok": 0.50, "cache_read_per_mtok": 0.01},
    "claude-haiku-4-5": {"input_per_mtok": 1.0, "output_per_mtok": 5.0},
}
# おすすめから外す名前（試験版・特定の用途向け・まとめて頼む版など）
NOT_RECOMMENDED = re.compile(r"preview|exp|experimental|cyber|codex|batch|nano|lite|image|-\d{8}$|:\w+$", re.I)


class KeyProblem(ValueError):
    """鍵を判別できない・受け付けられない・つながらない（画面にそのまま出す文）。"""


def detect(key: str) -> str | None:
    key = (key or "").strip()
    for prefix, provider in PREFIXES:
        if key.startswith(prefix):
            return provider
    return None


def mask(key: str) -> str:
    return "…" + key[-4:] if len(key) > 8 else "…"


def _get(http: httpx.Client, url: str, title: str, headers: dict, params: dict | None = None) -> dict:
    try:
        r = http.get(url, headers=headers, params=params, timeout=PROBE_SECONDS)
    except httpx.HTTPError as e:
        raise KeyProblem(f"{title} につながりませんでした（{type(e).__name__}）") from None
    if r.status_code in (401, 403):
        raise KeyProblem(f"{title} が鍵を受け付けませんでした（{r.status_code}）")
    if r.status_code >= 400:
        raise KeyProblem(f"{title} のモデル一覧を読めませんでした（{r.status_code}）")
    try:
        return r.json()
    except ValueError:
        raise KeyProblem(f"{title} の応答を読めませんでした") from None


class PublicPrices:
    """OpenRouter の公開のモデル一覧から、値段と能力を引く（鍵なしで読める。提供元の鍵は送らない）。
    読めなければ何も分からないだけ（値段は利用者が入れる）。PUBLIC_CACHE_SECONDS の間は読み直さない。"""

    def __init__(self, url: str | None = None) -> None:
        off = os.getenv("MODEL_PRICE_LOOKUP", "").strip().lower() in ("0", "off", "false", "no")
        self.url = "" if off else (PUBLIC_MODELS_URL if url is None else url)
        self.lock = threading.Lock()
        self.data: dict[str, dict] = {}
        self.at = 0.0

    def _load(self, http: httpx.Client) -> dict[str, dict]:
        with self.lock:
            if self.data and time.time() - self.at < PUBLIC_CACHE_SECONDS:
                return self.data
        out: dict[str, dict] = {}
        try:
            r = http.get(self.url, timeout=PROBE_SECONDS)
            items = r.json().get("data", []) if r.status_code == 200 else []
        except (httpx.HTTPError, ValueError) as e:
            log.info("公開のモデル一覧を読めません（%s）", type(e).__name__)
            items = []
        for m in items:
            mid = str(m.get("id", ""))
            if not mid or ":" in mid:                       # :batch・:free などの別の売り方は使わない
                continue
            info = _openrouter_info(m)
            out[mid.lower()] = info
            slug = str(m.get("canonical_slug") or "").lower()
            if slug:
                out.setdefault(slug, info)
        with self.lock:
            if out:
                self.data, self.at = out, time.time()
            return self.data

    def lookup(self, provider: str, model: str, http: httpx.Client) -> dict | None:
        """{price, capabilities, created}。見つからなければ None。"""
        if not self.url or provider not in PUBLIC_PREFIX:
            return None
        data = self._load(http)
        for name in _public_names(provider, model):
            if name in data:
                return data[name]
        return None


# 提供元のモデル名を、公開の一覧の名前に直す（Claude は claude-opus-5-5 → anthropic/claude-opus-5.5）
PUBLIC_PREFIX = {"anthropic": "anthropic/", "openai": "openai/", "gemini": "google/"}


def _public_names(provider: str, model: str) -> list[str]:
    base = model.lower().removeprefix("models/")
    names = [PUBLIC_PREFIX[provider] + base]
    if provider == "anthropic":
        names.append(PUBLIC_PREFIX[provider] + re.sub(r"-(\d+)-(\d+)$", r"-\1.\2", base))
    return names


def _openrouter_info(m: dict) -> dict:
    arch, params, pr = m.get("architecture") or {}, m.get("supported_parameters") or [], m.get("pricing") or {}
    caps = (["json_schema"] if "structured_outputs" in params or "response_format" in params else []) \
        + (["vision"] if "image" in (arch.get("input_modalities") or []) else [])
    try:
        price = {"input_per_mtok": round(float(pr["prompt"]) * 1e6, 6), "output_per_mtok": round(float(pr["completion"]) * 1e6, 6)}
        if min(price.values()) < 0:
            price = None
    except (KeyError, TypeError, ValueError):
        price = None
    return {"price": price, "capabilities": caps, "created": int(m.get("created") or 0),
            "context_tokens": int(m.get("context_length") or 0)}


def _family(model: str) -> str:
    """おすすめを同じ系統で重ねないための名前（数字と日付を外す。claude-opus-5-5 → claude-opus）。"""
    return re.sub(r"[-.]?\d+([-.]\d+)*", "", model.lower().split("/")[-1]).strip("-.")


def recommend(models: list[dict], n: int = RECOMMEND) -> None:
    """新しく、値段が分かり、JSON スキーマに沿える会話のモデルから、系統の違う n 個に recommended を付ける。"""
    ok = [m for m in models if m.get("price") and "json_schema" in (m.get("capabilities") or [])
          and not NOT_RECOMMENDED.search(m["model"])]
    ok.sort(key=lambda m: (m.get("created") or 0, m["model"]), reverse=True)
    seen: set[str] = set()
    for m in ok:
        fam = _family(m["model"])
        if fam in seen:
            continue
        seen.add(fam)
        m["recommended"] = True
        if len(seen) >= n:
            break


def list_models(key: str, http: httpx.Client, public: PublicPrices | None = None) -> tuple[str, list[dict]]:
    """鍵を判別し、その提供元で使える会話のモデル（[{model, title, capabilities, price, price_source, context_tokens,
    created, recommended}]）を返す。値段は 既知の値 → 提供元の一覧 → 公開の一覧 の順に埋める。
    capabilities・price が None のものは、どこにも分からないため、利用者が画面で入れる。"""
    public = PublicPrices(url="") if public is None else public      # 渡さなければ公開の一覧は引かない
    key = (key or "").strip()
    provider = detect(key)
    if provider is None:
        raise KeyProblem("鍵の形から提供元を判別できません（Anthropic・OpenAI・Google Gemini・OpenRouter の鍵に対応）")
    p = PROVIDERS[provider]
    title, out = p["title"], []
    if provider == "anthropic":
        data = _get(http, p["models_url"], title, {"x-api-key": key, "anthropic-version": "2023-06-01"}, {"limit": 100})
        for m in data.get("data", []):
            created = 0
            try:
                created = int(time.mktime(time.strptime(str(m.get("created_at", ""))[:19], "%Y-%m-%dT%H:%M:%S")))
            except (ValueError, OverflowError):
                pass
            out.append({"model": m["id"], "title": m.get("display_name") or m["id"], "capabilities": list(CAPABILITIES),
                        "price": PRICE_HINTS.get(m["id"]), "context_tokens": 0, "created": created})
    elif provider == "openrouter":
        _get(http, p["base_url"] + "/key", title, {"Authorization": f"Bearer {key}"})   # 一覧は鍵なしでも読めるので、鍵はここで確かめる
        data = _get(http, p["base_url"] + "/models", title, {"Authorization": f"Bearer {key}"})
        for m in data.get("data", []):
            arch, params, pr = m.get("architecture") or {}, m.get("supported_parameters") or [], m.get("pricing") or {}
            caps = (["json_schema"] if "structured_outputs" in params or "response_format" in params else []) \
                + (["vision"] if "image" in (arch.get("input_modalities") or []) else [])
            try:
                price = {"input_per_mtok": round(float(pr["prompt"]) * 1e6, 6),
                         "output_per_mtok": round(float(pr["completion"]) * 1e6, 6)}
            except (KeyError, TypeError, ValueError):
                price = None
            out.append({"model": m["id"], "title": m.get("name") or m["id"], "capabilities": caps, "price": price,
                        "context_tokens": int(m.get("context_length") or 0), "created": int(m.get("created") or 0),
                        **({"price_source": "provider"} if price else {})})
    else:                                                    # OpenAI・Gemini（OpenAI 互換の一覧は名前だけ）
        data = _get(http, p["base_url"] + "/models", title, {"Authorization": f"Bearer {key}"})
        for m in data.get("data", []):
            name = str(m.get("id", "")).removeprefix("models/")
            if name:
                out.append({"model": name, "title": name, "capabilities": None, "price": PRICE_HINTS.get(name),
                            "context_tokens": 0, "created": int(m.get("created") or 0)})
    out = [m for m in out if not NOT_CHAT.search(m["model"])]
    for m in out:
        if m.get("price") and "price_source" not in m:
            m["price_source"] = "known"
        if provider == "openrouter" or (m.get("price") and m.get("capabilities") is not None):
            continue
        info = public.lookup(provider, m["model"], http)       # 鍵は送らない
        if not info:
            continue
        if not m.get("price") and info["price"]:
            m["price"], m["price_source"] = info["price"], "public"
        if m.get("capabilities") is None:
            m["capabilities"] = info["capabilities"]
        m["created"] = m.get("created") or info["created"]
        m["context_tokens"] = m.get("context_tokens") or info["context_tokens"]
    recommend(out)
    out.sort(key=lambda m: m["model"])
    return provider, out


def normalize_url(url: str) -> str:
    """ローカルのサーバーの URL をそろえる（末尾の / を外し、/v1 がなければ足す）。"""
    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise KeyProblem("URL は http:// か https:// で始めてください（例: http://localhost:11434/v1）")
    return url if url.endswith("/v1") else url + "/v1"


def list_local_models(url: str, key: str, http: httpx.Client) -> tuple[str, list[dict]]:
    """ローカルのサーバー（OpenAI 互換）のモデル一覧。能力は分からないので JSON スキーマだけを既定にし、利用者が直す。"""
    base = normalize_url(url)
    headers = {"Authorization": f"Bearer {key.strip()}"} if key and key.strip() else {}
    data = _get(http, base + "/models", base, headers)
    out = [{"model": str(m.get("id", "")), "title": str(m.get("id", "")), "capabilities": ["json_schema"],
            "price": {"input_per_mtok": 0.0, "output_per_mtok": 0.0}, "context_tokens": 0}
           for m in data.get("data", []) if m.get("id")]
    out = [m for m in out if not NOT_CHAT.search(m["model"])]
    out.sort(key=lambda m: m["model"])
    return base, out


def clean_choice(m: dict) -> dict:
    """画面から受け取った 1 つのモデルの選択を確かめる（名前・能力・値段）。"""
    model = str(m.get("model", "")).strip()
    if not model:
        raise KeyProblem("モデル名がありません")
    caps = [c for c in (m.get("capabilities") or []) if c in CAPABILITIES]
    price = m.get("price")
    try:
        price = {k: float(v) for k, v in (price or {}).items() if k in ("input_per_mtok", "output_per_mtok", "cache_read_per_mtok")}
    except (TypeError, ValueError):
        raise KeyProblem(f"{model} の値段が数ではありません") from None
    if price and min(price.values()) < 0:
        raise KeyProblem(f"{model} の値段は 0 以上にしてください")
    unpriced = "input_per_mtok" not in price or "output_per_mtok" not in price
    if unpriced and m.get("unpriced") is not True:
        raise KeyProblem(f"{model} の値段（入力・出力、100 万トークンあたりのドル）を入れてください。無料なら 0。"
                         "分からなければ「値段なしで使う」（費用を数えられず、上限で止まりません）")
    return {"model": model, "title": str(m.get("title") or model)[:80], "capabilities": caps,
            "price": {} if unpriced else price, "context_tokens": int(m.get("context_tokens") or 0),
            **({"unpriced": True} if unpriced else {})}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", text.lower()).strip("-")[:60]


class KeyStore:
    """画面から入れた鍵と、その鍵で使うモデル。file を渡すとそこに残す（立ち上げ直しても使える）。"""

    def __init__(self, file: Path | None = None) -> None:
        self.file = file
        self.lock = threading.Lock()
        self.entries: list[dict] = []
        self.default = ""                                # 画面で「このモデルを使う」と選んだモデル（立ち上げ直しても既定）
        if file and file.exists():
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                self.entries, self.default = data.get("keys", []), str(data.get("default") or "")
            except (OSError, ValueError) as e:
                log.warning("鍵の記録を読めません（%s）", e)

    def _save(self) -> None:
        if not self.file:
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.file.parent, 0o700)       # 鍵の置き場は持ち主だけが読める
        except OSError:
            pass
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"keys": self.entries, **({"default": self.default} if self.default else {})},
                                  ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self.file)

    def set_default(self, model_id: str) -> None:
        with self.lock:
            self.default = model_id
            self._save()

    def add(self, key: str, provider: str, models: list[dict], taken: set[str], base_url: str = "") -> dict:
        """鍵を残し、モデルに窓口の id を付ける（taken = すでにある id。重なれば番号を足す）。
        同じ提供元・同じ鍵（・同じ URL）がもうあれば、そこにモデルを足す（同じモデルは足し直さない）。
        戻り値の added は、今回の選択に当たるモデルの id（足し直さなかったものはもとの id）。"""
        with self.lock:
            used = set(taken) | {m["id"] for e in self.entries for m in e["models"]}
            same = next((e for e in self.entries if e.get("provider") == provider and e.get("key") == key.strip()
                         and e.get("base_url", "") == base_url), None)
            have = {m["model"]: m["id"] for m in same["models"]} if same else {}
            out, picked = [], []
            for m in models:
                if m["model"] in have:
                    picked.append(have[m["model"]])
                    continue
                base = f"{provider}-{_slug(m['model'])}"
                mid, n = base, 2
                while mid in used:
                    mid, n = f"{base}-{n}", n + 1
                used.add(mid)
                out.append({**m, "id": mid, "title": m["title"] if m["title"] != m["model"] or provider == "local"
                            else f"{PROVIDERS[provider]['title']} {m['model']}"})
                picked.append(mid)
            if same:
                same["models"].extend(out)
                entry = same
            else:
                entry = {"id": f"{provider}-{secrets.token_hex(3)}", "provider": provider, "key": key.strip(),
                         "added": time.time(), "models": out, **({"base_url": base_url} if base_url else {})}
                self.entries.append(entry)
            self._save()
            return {**entry, "added_ids": picked, "new_models": out}

    def remove(self, entry_id: str) -> dict | None:
        with self.lock:
            for e in self.entries:
                if e["id"] == entry_id:
                    self.entries.remove(e)
                    if self.default in {m["id"] for m in e["models"]}:
                        self.default = ""
                    self._save()
                    return e
        return None

    def public(self) -> list[dict]:
        """画面に返す形（鍵そのものは返さない）。"""
        with self.lock:
            return [{"id": e["id"], "provider": e["provider"], "provider_title": PROVIDERS[e["provider"]]["title"],
                     "key": mask(e["key"]) if e["key"] else "", "added": e.get("added", 0), "base_url": e.get("base_url", ""),
                     "models": [{"id": m["id"], "title": m["title"], "model": m["model"],
                                 **({"unpriced": True} if m.get("unpriced") else {})} for m in e["models"]]}
                    for e in self.entries if e.get("provider") in PROVIDERS]

    def specs(self, entry: dict | None = None) -> list[ModelSpec]:
        with self.lock:
            entries = [entry] if entry else list(self.entries)
        return [spec_for(e, m) for e in entries if e.get("provider") in PROVIDERS for m in e["models"]]


def spec_for(entry: dict, m: dict) -> ModelSpec:
    p = PROVIDERS[entry["provider"]]
    local = entry["provider"] == "local"
    return ModelSpec(id=m["id"], title=m["title"], provider=p["provider"], base_url=entry.get("base_url") or p["base_url"],
                     api_key=entry["key"] or "none", model=m["model"], capabilities=list(m.get("capabilities") or []),
                     max_concurrency=2 if local else 4, context_tokens=int(m.get("context_tokens") or 0),
                     price={} if local else dict(m.get("price") or {}), external=not local, timeout=900.0 if local else 300.0,
                     unmetered=bool(m.get("unpriced")) and not local,
                     # OpenAI の新しいモデルは temperature を受け付けない
                     drop_params=["temperature"] if entry["provider"] == "openai" else [])
