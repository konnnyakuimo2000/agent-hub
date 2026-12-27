"""費用の記録と上限（docs/protocol.md。M3）。

- 値段を書いたモデル（Web API）の呼び出しごとに、費用（ドル）を足す。日ごと（この PC の日付）と調査ごと
- 上限（models.toml の [limits]）: daily_usd は今日の合計、run_usd は 1 つの調査の合計。
  上限に達していたら、値段のあるモデルへは送る前に断る（値段のないモデル＝ローカルのモデルは断らない）
- 同じ調査から値段のあるモデルへの呼び出しは、調査ごとの鍵（lock_for）で 1 件ずつにし、予算の判定から費用の記録までを
  その中で行う。前は判定を送る前に 1 回だけ行い、費用は送信枠を返した後に足していたので、同じ調査から同時に来た
  呼び出しが、最初の費用が記録される前にすべて判定を通っていた（再レビュー 4）
- 送る前に、その呼び出しの最大の費用の見込み（estimate_usd）を予約する（reserve）。使用済み＋ほかの呼び出しの予約＋
  この見込みが上限を超えるなら送らない。応答の後に予約を外し、実際の費用を足す（release・add）。別々の調査が
  同時に送っても、最後の 1 回が大きくても、日ごと・調査ごとの上限を超えない（全体レビュー P2-2）。
  見込みは多めに取る: 入力は文字数をトークン数とみなし、出力は依頼の max_tokens（なければモデルの設定の max_tokens）
  まで出るとみなす。上限の近くで収まらないときは、その呼び出しの出力の上限を、残りに収まる量まで縮めて送る
  （fit_output。MIN_OUTPUT_TOKENS より少なくなるなら断る）。予算をほぼ使い切れるが、上限の近くでは長い出力が途中で切れる。
  例外: OpenAI 互換の上流は、依頼に出力の上限がなければ設定の max_tokens を超えて書くことがある（その分は応答の後に足す）
- 使用量が返らなかった呼び出しは「未計測」として数える（0 ドルの呼び出しと区別する）。その見込みの額は
  「未計測の見込み」（estimated）として上限の判定に入れる（今日の費用 today_usd には入れない）
- file を渡すと、日ごとの合計と調査ごとの合計をそこに残す（窓口を立ち上げ直しても、今日の分を数え直さない）
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

KEEP_RUNS = 500     # 覚えておく調査の数（古いものから忘れる）
IMAGE_TOKENS = 2000  # 画像 1 枚の入力の見込み（トークン）
MIN_OUTPUT_TOKENS = 1024   # 上限の近くで出力の上限を縮めるとき、これより少なくはしない（少なすぎる答えは役に立たない）


def estimate_usd(spec, body: dict, messages: list) -> float:
    """この呼び出しの費用の見込みの上限（ドル）。値段のないモデルは 0。
    入力は文字数をそのままトークン数とみなす（日本語でもおおむね多め）。画像は 1 枚 IMAGE_TOKENS。
    出力は依頼の max_completion_tokens・max_tokens、なければモデルの設定の max_tokens まで出るとみなす。"""
    if not spec.price:
        return 0.0
    return spec.cost({"prompt_tokens": input_tokens(body, messages), "completion_tokens": output_cap(spec, body)})


def output_cap(spec, body: dict) -> int:
    return int(body.get("max_completion_tokens") or body.get("max_tokens") or spec.max_tokens)


def cap_key(spec, body: dict) -> str | None:
    """出力の上限を書く項目の名前。依頼に書いてあればその項目。OpenAI の推論モデルは max_tokens を受け付けないので
    max_completion_tokens。そのモデルが受け付けない項目なら None（縮められない）。"""
    if "max_completion_tokens" in body:
        key = "max_completion_tokens"
    elif "max_tokens" in body or spec.provider == "anthropic":
        key = "max_tokens"
    else:
        key = "max_completion_tokens" if "api.openai.com" in (spec.base_url or "") else "max_tokens"
    return None if key in (spec.drop_params or []) else key


def with_output_cap(spec, body: dict) -> dict:
    """出力の上限を書いた依頼。依頼に上限がなければ、見込みに使うモデルの設定の max_tokens を、上流が受け付ける項目で書き足す
    （見込みは max_tokens まで出るとして予約するので、送る依頼にも同じ上限を付けないと、予約より多く出せてしまう）。
    そのモデルが上限の項目を受け付けない（drop_params）ときは、そのまま（上限を付けられない。見込みは上限を超えうる）。"""
    if body.get("max_completion_tokens") or body.get("max_tokens"):
        return body
    key = cap_key(spec, body)
    return {**body, key: int(spec.max_tokens)} if key else body


def fit_output(spec, body: dict, messages: list, room: float | None) -> dict | None:
    """残りの予算 room（ドル）に収まるように出力の上限を縮めた依頼。縮めても MIN_OUTPUT_TOKENS に届かない、
    縮める必要がない、縮められないなら None。"""
    per_token = float((spec.price or {}).get("output_per_mtok", 0)) / 1_000_000
    key = cap_key(spec, body)
    if room is None or per_token <= 0 or not key:
        return None
    fits = int((room - spec.cost({"prompt_tokens": input_tokens(body, messages)})) / per_token)
    if fits < MIN_OUTPUT_TOKENS or fits >= output_cap(spec, body):
        return None
    return {**{k: v for k, v in body.items() if k not in ("max_tokens", "max_completion_tokens")}, key: fits}


def input_tokens(body: dict, messages: list) -> int:
    """入力のトークン数の多めの見込み（文字数。画像は 1 枚 IMAGE_TOKENS）。"""
    chars, images = 0, 0
    for m in messages:
        c = m.get("content") if isinstance(m, dict) else None
        if isinstance(c, str):
            chars += len(c)
        elif isinstance(c, list):
            for part in c:
                if isinstance(part, dict) and part.get("type") == "text":
                    chars += len(str(part.get("text") or ""))
                elif part:
                    images += 1
        if isinstance(m, dict) and m.get("tool_calls"):
            chars += len(json.dumps(m["tool_calls"], ensure_ascii=False))
        chars += 8                                               # 役割などの区切り
    for k in ("tools", "response_format"):                       # 形式の指定も入力に入る
        if body.get(k):
            chars += len(json.dumps(body[k], ensure_ascii=False))
    return chars + images * IMAGE_TOKENS


def today() -> str:
    return time.strftime("%Y-%m-%d")


class Spend:
    def __init__(self, limits: dict | None = None, file: Path | None = None) -> None:
        self.limits = {k: float(v) for k, v in (limits or {}).items() if v}
        self.file = file
        self.lock = threading.Lock()
        self.day = today()
        self.daily: dict[str, float] = {}        # モデル → 今日の費用
        self.runs: dict[str, dict] = {}          # 調査 → {usd, models: {モデル: 費用}, unmeasured, updated}
        self.unmeasured: dict[str, int] = {}     # モデル → 今日の未計測の呼び出しの数
        self.estimated = 0.0                     # 今日の未計測の呼び出しの見込みの額（上限の判定に入れる）
        self.pending: dict[int, tuple[str | None, float]] = {}   # 送っている呼び出しの予約: 番号 → (調査, 見込み)
        self._ticket = 0
        self._run_locks: dict[str, threading.Lock] = {}
        self._load()

    def _load(self) -> None:
        if not self.file or not self.file.exists():
            return
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            log.warning("費用の記録を読めません（%s）。0 から数えます", e)
            return
        if data.get("day") == self.day:
            self.daily = {k: float(v) for k, v in data.get("daily", {}).items()}
            self.unmeasured = {k: int(v) for k, v in data.get("unmeasured", {}).items()}
            self.estimated = float(data.get("estimated", 0.0))
        self.runs = data.get("runs", {})

    def _save(self) -> None:
        if not self.file:
            return
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"day": self.day, "daily": self.daily, "unmeasured": self.unmeasured,
                                       "estimated": self.estimated, "runs": self.runs}, ensure_ascii=False),
                           encoding="utf-8")
            tmp.replace(self.file)
        except OSError as e:
            log.warning("費用の記録を残せません: %s", e)

    def _roll(self) -> None:
        if today() != self.day:                  # 日付が変わった
            self.day, self.daily, self.unmeasured, self.estimated = today(), {}, {}, 0.0

    def lock_for(self, budget: str) -> threading.Lock:
        """同じ調査の、値段のあるモデルへの呼び出しを 1 件ずつにする鍵（予算の判定から費用の記録まで持つ）。"""
        with self.lock:
            return self._run_locks.setdefault(budget, threading.Lock())

    def add_unmeasured(self, model: str, budget: str | None, estimate: float = 0.0) -> None:
        """値段のあるモデルの呼び出しで、使用量が返らなかった（費用を測れなかった）。estimate はその呼び出しの見込みの額で、
        上限の判定に入れる（費用の合計には入れない）。"""
        with self.lock:
            self._roll()
            self.unmeasured[model] = self.unmeasured.get(model, 0) + 1
            self.estimated += estimate
            if budget:
                r = self.runs.setdefault(budget, {"usd": 0.0, "models": {}})
                r["unmeasured"] = r.get("unmeasured", 0) + 1
                r["estimated"] = r.get("estimated", 0.0) + estimate
                r["updated"] = time.time()
            self._save()

    def reserve(self, budget: str | None, estimate: float) -> tuple[str, int | None]:
        """値段のあるモデルへ送る前に、見込みの額を予約する。上限を超えるおそれがあれば（理由, None）、
        通れば（"", 予約の番号）。番号は応答の後に release に渡す。"""
        with self.lock:
            self._roll()
            held = sum(usd for _, usd in self.pending.values())
            checks = [("今日の", self.limits.get("daily_usd"), sum(self.daily.values()) + self.estimated, held)]
            if budget:
                r = self.runs.get(budget, {})
                checks.append(("この調査の", self.limits.get("run_usd"), r.get("usd", 0.0) + r.get("estimated", 0.0),
                               sum(usd for b, usd in self.pending.values() if b == budget)))
            for what, limit, used, others in checks:
                if not limit:
                    continue
                if used >= limit:
                    return f"{what}費用の上限（${limit:.2f}）に達しました（${used:.4f}）", None
                if used + others + estimate > limit:
                    return (f"{what}費用の上限（${limit:.2f}）を超えるおそれがあるため送りません（使用済み ${used:.4f}、"
                            f"送っている呼び出しの見込み ${others:.4f}、この呼び出しの見込み最大 ${estimate:.4f}）"), None
            self._ticket += 1
            self.pending[self._ticket] = (budget, estimate)
            return "", self._ticket

    def room(self, budget: str | None) -> float | None:
        """上限までの残り（ドル。送っている呼び出しの予約を引く）。上限がなければ None。"""
        with self.lock:
            self._roll()
            held = sum(usd for _, usd in self.pending.values())
            rooms = []
            if self.limits.get("daily_usd"):
                rooms.append(self.limits["daily_usd"] - sum(self.daily.values()) - self.estimated - held)
            if budget and self.limits.get("run_usd"):
                r = self.runs.get(budget, {})
                rooms.append(self.limits["run_usd"] - r.get("usd", 0.0) - r.get("estimated", 0.0)
                             - sum(usd for b, usd in self.pending.values() if b == budget))
            return min(rooms) if rooms else None

    def release(self, ticket: int | None) -> None:
        """予約を外す（応答の後。何度呼んでもよい）。"""
        if ticket is not None:
            with self.lock:
                self.pending.pop(ticket, None)

    def reserved(self, ticket: int | None) -> float:
        with self.lock:
            return self.pending.get(ticket, (None, 0.0))[1] if ticket is not None else 0.0

    def _trim(self) -> None:
        if len(self.runs) > KEEP_RUNS:
            for key in sorted(self.runs, key=lambda k: self.runs[k].get("updated", 0))[:len(self.runs) - KEEP_RUNS]:
                del self.runs[key]

    def add(self, model: str, budget: str | None, usd: float) -> None:
        if usd <= 0:
            return
        with self.lock:
            self._roll()
            self.daily[model] = self.daily.get(model, 0.0) + usd
            if budget:
                r = self.runs.setdefault(budget, {"usd": 0.0, "models": {}})
                r["usd"] += usd
                r["models"][model] = r["models"].get(model, 0.0) + usd
                r["updated"] = time.time()
                self._trim()
            self._save()

    def answered(self, budget: str | None, role: str, model: str, upstream: str, ok: bool = True) -> None:
        """この調査の呼び出しに、実際に応答したモデル（窓口のモデルの id と、上流が名乗ったモデル名）を役割ごとに数える。
        値段のないモデルも数える（画面の「応答したモデル」。割り当てではなく、実際に答えたもの）。
        ok=False は、送ったが失敗した呼び出し（断った呼び出しは数えない）。"""
        if not budget:
            return
        with self.lock:
            r = self.runs.setdefault(budget, {"usd": 0.0, "models": {}})
            a = r.setdefault("answered", {}).setdefault(f"{role}\t{model}", {"role": role, "model": model,
                                                                            "upstream": [], "calls": 0, "failed": 0})
            if ok:
                a["calls"] += 1
                if upstream and upstream not in a["upstream"]:
                    a["upstream"].append(upstream)
            else:
                a["failed"] += 1
            r["updated"] = time.time()
            self._trim()
            self._save()

    def run(self, budget: str) -> dict:
        with self.lock:
            r = self.runs.get(budget) or {"usd": 0.0, "models": {}}
            return {"usd": round(r["usd"], 6), "models": {k: round(v, 6) for k, v in r["models"].items()},
                    "unmeasured": r.get("unmeasured", 0), "estimated_usd": round(r.get("estimated", 0.0), 6),
                    "limit_usd": self.limits.get("run_usd"),
                    "answered": [dict(a, upstream=list(a["upstream"])) for a in r.get("answered", {}).values()]}

    def as_dict(self) -> dict:
        with self.lock:
            self._roll()
            return {"day": self.day, "today_usd": round(sum(self.daily.values()), 6),
                    "today_by_model": {k: round(v, 6) for k, v in self.daily.items()},
                    "unmeasured_today": sum(self.unmeasured.values()), "estimated_today_usd": round(self.estimated, 6),
                    "reserved_usd": round(sum(usd for _, usd in self.pending.values()), 6), "limits": self.limits}
