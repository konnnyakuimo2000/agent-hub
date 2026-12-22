<!-- 接続と使用量。part="agent" は「エージェント」のタブの下（つなぐ先・エージェントとそれが使う検索などの確認）、
     part="models" は「モデル」のタブの下（モデルごとの呼び出し・費用・上限、開いている調査の費用） -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { onMount } from "svelte";
  import { api, gatewayBase, needConnect } from "../../core/api.ts";
  import { DESKTOP } from "../../core/desktop.ts";
  import { ctx } from "../../core/ctx.ts";
  import { agentStatus, agents, catalog, modelStatus } from "../../stores/state.ts";
  import { refreshStatus } from "../../panels/settings.ts";
  import { fmtNum, fmtUsd, isPriced } from "../../panels/models.ts";
  import StatusDot from "./StatusDot.svelte";

  let { part }: { part: "agent" | "models" } = $props();

  const time = (at: number) => new Date(at).toLocaleTimeString("ja-JP");
  const st = $derived($agentStatus.data);
  const name = $derived($agents[ctx.agentId]?.name || ctx.agentId);
  const checks = $derived(Object.values(st?.checks || {}));

  const gw = $derived($modelStatus.data);
  const usage = $derived(gw?.models || {});
  const spend = $derived(gw?.spend || {});
  const limits = $derived(spend.limits || {});
  const models = $derived($catalog?.models || Object.keys(usage).map((id) => ({ id, title: id })));
  const unmeasured = $derived(Object.values(usage).reduce((n: number, s: any) => n + (s.unmeasured || 0), 0) as number);

  // 開いている調査の費用（窓口が数えたもの）
  const runId = ctx.runId;
  let cost = $state(t("common.loading"));
  async function loadCost() {
    if (!runId) return;
    try {
      const u = await api(`/api/runs/${encodeURIComponent(runId)}/usage`);
      cost = `${fmtUsd(u.usd || 0)}${u.unmeasured ? ` · ${t("cost.unmeasured", { n: u.unmeasured })}` : ""}${u.limit_usd ? ` · ${t("cost.limit", { usd: fmtUsd(u.limit_usd) })}` : ""}`;
    } catch (err) { cost = t("common.readFailed", { why: (err as Error).message }); }
  }
  onMount(() => { refreshStatus(); loadCost(); });
</script>

{#if part === "agent"}
{#if DESKTOP}
  <h4>{t("connect.title")}</h4>
  <p class="spend mono">{gatewayBase() || t("status.notSet")}</p>
  <div class="fbtns"><button type="button" id="changeGateway" onclick={() => needConnect.set(true)}>{t("status.change")}</button></div>
{/if}
{#if !st}
  <p class="note">{t("status.notChecked")}</p>
{:else}
  <p class="since">{t("status.checkedAt", { time: time($agentStatus.at) })}</p>
  {#if !st.ok}
    <p class="ngline"><i class="dot ng"></i>{t("status.agentUnreachable", { name, why: st.error || t("status.noReply") })}</p>
  {:else}
    <table class="usage"><thead><tr><th>{t("status.check")}</th><th>{t("status.result")}</th></tr></thead><tbody>
      <tr><td>{t("status.agentRow", { name })}</td><td><i class="dot ok"></i>{t("status.replied")}</td></tr>
      {#each checks as c (c.title)}
        <tr><td>{c.title}</td><td>
          {#if c.ok}<i class="dot ok"></i>{t("status.repliedIn", { s: c.seconds ?? "?" })}
          {:else}<i class="dot ng"></i>{c.error || t("status.noReply")}{c.hint ? ` · ${c.hint}` : ""}{/if}
        </td></tr>
      {/each}
      {#if st.model}<tr><td>{t("status.agentModel")}</td><td class="mono">{st.model}</td></tr>{/if}
    </tbody></table>
  {/if}
{/if}

{:else}
{#if !gw}
  <p class="ngline"><i class="dot ng"></i>{t("status.modelGwDown")}</p>
{:else}
  <p class="since">{t("status.checkedAtList", { time: time($modelStatus.at) })}</p>
  <table class="usage"><thead><tr><th>{t("status.model")}</th><th>{t("status.conn")}</th><th>{t("status.calls")}</th><th>{t("status.tokens")}</th><th>{t("status.costUsd")}</th></tr></thead><tbody>
    {#each models as m (m.id)}
      {@const s = usage[m.id] || {}}
      <tr><td>{m.title}</td><td><StatusDot id={m.id} />{s.ok ? t("time.sec", { s: s.seconds ?? "?" }) : s.error || t("status.noReply")}</td>
        <td class="mono">{fmtNum(s.calls)}{s.errors ? t("model.failed", { n: fmtNum(s.errors) }) : ""}{s.refused ? t("status.refused", { n: fmtNum(s.refused) }) : ""}{s.unmeasured ? t("cost.unmeasuredParen", { n: fmtNum(s.unmeasured) }) : ""}</td>
        <td class="mono">{fmtNum(s.prompt_tokens)} / {fmtNum(s.completion_tokens)}</td><td class="mono">{isPriced(m) ? fmtUsd(s.cost_usd || 0) : "—"}</td></tr>
    {/each}
  </tbody></table>
  <p class="since">{t("status.sinceStart")}</p>
  {#if unmeasured || spend.unmeasured_today}<p class="spend warn">{t("status.unmeasuredToday", { n: fmtNum(spend.unmeasured_today || unmeasured) })}</p>{/if}
  <p class="spend">{limits.daily_usd || limits.run_usd
    ? t("status.limits", { list: [limits.daily_usd ? t("status.perDay", { usd: fmtUsd(limits.daily_usd) }) : "", limits.run_usd ? t("status.perRun", { usd: fmtUsd(limits.run_usd) }) : ""].filter(Boolean).join(", ") })
    : t("status.noLimit")}</p>
{/if}
{#if runId}
  <p class="spend">{t("status.openRunCost")}: <span id="runCostLine">{cost}</span></p>
{/if}
{/if}
<div class="fbtns"><button type="button" id="recheck" onclick={refreshStatus}>{t("status.recheck")}</button></div>
