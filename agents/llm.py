"""Общий вызов Claude для ИИ-агентов (задание 17.12 «4 ИИ-агента монтажа в пределах $10 в месяц»).

- Цена считается по `config.json → pricing` (вход, выход, запись и чтение кэша, длинный промпт Haiku, скидка
  пакетного режима, веб-поиск). В коде цены не зашиты.
- Каждый вызов сначала проходит общий лимит дня и месяца (`covers/budget.gate`, все запуски вместе) и лимит
  агента в месяц (`config.agents.budget_usd_month`). Лимит кончился — агент выключается, система работает как
  раньше (шаблон `daily_format`, проверка без режиссёра).
- Журнал расходов общий: `_autoedit_state/agents_budget.json`, поле `by` — по агентам (`who=`).
- Пакетный режим (Batch API, вдвое дешевле): ждём до `agents.batch_wait_min` минут, потом отменяем пакет и
  делаем обычный вызов (отметка `via = "direct_after_batch"` в отчёте).
- Неизменная часть промпта идёт с `cache_control` (кэш на 1 час: пакет может ждать дольше 5 минут).
Ключ API берётся из окружения и никуда не печатается.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

AGENTS = ("writer", "critic", "director", "scout", "labeler")


class AgentOff(RuntimeError):
    """Агент сейчас не может тратить (лимит дня, месяца или агента) — работаем без него."""


class AgentFailed(RuntimeError):
    """API не ответил, ответ не по схеме или модель отказалась — работаем без агента."""


def price(cfg: dict, model: str, usage: dict, batch: bool = False, searches: int = 0) -> float:
    """Стоимость одного ответа, $ (по таблице config.pricing; кэш на 1 час — своя цена записи)."""
    pr = cfg.get("pricing") or {}
    p = dict((pr.get("usd_per_mtok") or {}).get(model) or {})
    if not p:
        raise KeyError(f"нет цены модели {model} в config.pricing")
    inp = int(usage.get("input_tokens") or 0)
    cr = int(usage.get("cache_read_input_tokens") or 0)
    cw = int(usage.get("cache_creation_input_tokens") or 0)
    cw1h = int(usage.get("cache_creation_1h") or 0)
    out = int(usage.get("output_tokens") or 0)
    if p.get("long_prompt_over") and inp + cr + cw > p["long_prompt_over"]:
        p.update(p.get("long") or {})
    cw5 = max(0, cw - cw1h)
    usd = (inp * p["input"] + cr * p.get("cache_read", p["input"]) + cw5 * p.get("cache_write_5m", p["input"])
           + cw1h * p.get("cache_write_1h", p.get("cache_write_5m", p["input"])) + out * p["output"]) / 1e6
    if batch:
        usd *= float(pr.get("batch_discount", 0.5))
    usd += searches * float(pr.get("web_search_per_1000", 10.0)) / 1000
    return round(usd, 6)


def usage_of(msg) -> dict:
    """usage ответа SDK → словарь (с разбивкой записи кэша 5 мин / 1 час, если она есть)."""
    u = getattr(msg, "usage", None)
    if u is None:
        return {}
    d = {k: int(getattr(u, k, 0) or 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                                  "cache_creation_input_tokens")}
    cc = getattr(u, "cache_creation", None)
    if cc is not None:
        d["cache_creation_1h"] = int(getattr(cc, "ephemeral_1h_input_tokens", 0) or 0)
    stu = getattr(u, "server_tool_use", None)
    d["web_search_requests"] = int(getattr(stu, "web_search_requests", 0) or 0) if stu is not None else 0
    return d


@dataclass
class Spend:
    """Расход агентов за запуск поверх общего журнала бюджета."""
    cfg: dict
    data: dict = field(default_factory=dict)         # _autoedit_state/agents_budget.json (меняется на месте)
    now: datetime | None = None
    rows: list = field(default_factory=list)          # по вызову: who, model, via, токены, $

    def _budget(self):
        from covers.budget import Budget
        return Budget(self.data, (self.cfg.get("budget") or {}).get("monthly_usd", 10.0), now=self.now)

    def agent_cap(self, who: str) -> float | None:
        caps = (self.cfg.get("agents") or {}).get("budget_usd_month") or {}
        return None if caps.get(who) is None else float(caps[who])

    def agent_spent(self, who: str) -> float:
        return float((self._budget().month.get("by") or {}).get(who, 0.0))

    def refuse(self, who: str, est: float) -> str | None:
        """Причина отказа или None: общий лимит дня/месяца, потом лимит агента."""
        from covers.budget import gate
        _, why = gate(self.cfg, self.data, est, now=self.now)
        if why:
            return why
        cap = self.agent_cap(who)
        if cap is not None and self.agent_spent(who) + est > cap:
            return f"лимит агента {who} ${cap:.2f} на месяц исчерпан (потрачено ${self.agent_spent(who):.2f})"
        return None

    def add(self, who: str, model: str, usage: dict, via: str) -> float:
        usd = price(self.cfg, model, usage, batch=via == "batch", searches=usage.get("web_search_requests", 0))
        self._budget().add(usd, 1, who=who)
        self.rows.append({"who": who, "model": model, "via": via, **{k: usage.get(k, 0) for k in (
            "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens",
            "web_search_requests")}, "usd": round(usd, 5)})
        return usd

    def total(self, who: str | None = None) -> float:
        return round(sum(r["usd"] for r in self.rows if who is None or r["who"] == who), 5)

    def summary(self) -> str:
        """Строка для отчёта: сегодня, за месяц и по агентам."""
        b = self._budget()
        by = b.month.get("by") or {}
        parts = ", ".join(f"{k} ${float(by.get(k, 0)):.3f}" for k in AGENTS if by.get(k))
        return (f"Claude: за этот запуск ${self.total():.3f}; сегодня ${b.today:.3f}; за месяц ${b.spent:.2f} "
                f"из ${b.limit:.2f}" + (f" ({parts})" if parts else ""))


def make_client():
    from analyze import vision as vis
    return vis.make_client()


def text_of(msg) -> str:
    return "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")


def parse_json(msg) -> dict:
    if getattr(msg, "stop_reason", None) == "refusal":
        raise AgentFailed("модель отказалась отвечать")
    if getattr(msg, "stop_reason", None) == "max_tokens":
        raise AgentFailed("ответ обрезан по max_tokens")
    t = text_of(msg).strip()
    if t.startswith("```"):
        t = t.strip("`").removeprefix("json").strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError as e:
        raise AgentFailed(f"ответ не JSON: {e}") from e


def _cfg_agents(cfg: dict) -> dict:
    return cfg.get("agents") or {}


def call(client, spend: Spend, who: str, params: dict, est_usd: float, batch: bool = False,
         sleep=time.sleep, clock=time.monotonic) -> tuple[object, str]:
    """Один ответ модели. → (сообщение, via: "direct" | "batch" | "direct_after_batch").
    AgentOff — лимит; AgentFailed — нет ответа (вызывающий работает без агента)."""
    why = spend.refuse(who, est_usd)
    if why:
        raise AgentOff(why)
    model = params["model"]
    via = "direct"
    msg = None
    if batch:
        ac = _cfg_agents(spend.cfg)
        wait_s = float(ac.get("batch_wait_min", 20)) * 60
        try:
            b = client.messages.batches.create(requests=[{"custom_id": f"{who}-1", "params": params}])
            t0 = clock()
            while b.processing_status != "ended" and clock() - t0 < wait_s:
                sleep(float(ac.get("batch_poll_s", 20)))
                b = client.messages.batches.retrieve(b.id)
            if b.processing_status == "ended":
                for r in client.messages.batches.results(b.id):
                    if r.result.type == "succeeded":
                        msg, via = r.result.message, "batch"
            else:
                try:
                    client.messages.batches.cancel(b.id)
                except Exception:                       # noqa: BLE001 — отмена не обязательна
                    pass
            if msg is None:
                via = "direct_after_batch"
        except Exception as e:                          # noqa: BLE001 — пакет не принят → обычный вызов
            print(f"  {who}: пакетный режим не сработал ({type(e).__name__}) — обычный вызов", flush=True)
            via = "direct_after_batch"
    if msg is None:
        try:
            msg = client.messages.create(**params)
        except Exception as e:                          # noqa: BLE001
            raise AgentFailed(f"API Claude не ответил: {type(e).__name__}: {str(e)[:160]}") from e
    spend.add(who, model, usage_of(msg), via)
    return msg, via


def section(text: str, name: str, on: bool) -> str:
    """Раздел промпта между «<!-- имя -->» и «<!-- /имя -->»: on — остаётся без пометок, иначе его нет — текст ровно прежний."""
    import re
    return re.sub(rf"<!-- {name} -->\n(.*?)<!-- /{name} -->\n\n", (lambda m: m[1] + "\n") if on else "", text, flags=re.S)


def system_blocks(static_text: str, ttl: str = "1h") -> list[dict]:
    """Неизменная часть промпта — один блок с кэшем (чтение кэша в 10–20 раз дешевле входа)."""
    return [{"type": "text", "text": static_text, "cache_control": {"type": "ephemeral", "ttl": ttl}}]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
