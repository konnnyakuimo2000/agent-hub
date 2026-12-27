<!-- 設定のパネル（状態と操作は panels/settings.ts）。Codex・Claude Code の設定の形: 左に項目、右にその中身を 1 行ずつ
     （名前と短い説明が左、切り替え・選択・ボタンが右）。変えた値はその場で保存する（適用・保存のボタンはない）。
     開いたら見出しへ、閉じたら開いたボタンへフォーカスを移す。Esc で閉じる -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { agents } from "../../stores/state.ts";
  import { TABS, closePanel, panel, setTab, useRun } from "../../panels/settings.ts";
  import type { Tab } from "../../panels/settings.ts";
  import { invalidChoices } from "../../panels/models.ts";
  import AgentTab from "./AgentTab.svelte";
  import ModelsTab from "./ModelsTab.svelte";
  import DisplayTab from "./DisplayTab.svelte";
  import UsageTab from "./UsageTab.svelte";
  import RunDetail from "./RunDetail.svelte";

  let title: HTMLElement | undefined = $state();
  const open = $derived($panel.open);
  const tab = $derived($panel.tab);
  const run = $derived($panel.run);
  const tabs = $derived(run ? [...TABS, ["run", t("settings.runDetail")] as [Tab, string]] : TABS);
  const heading = $derived(tabs.find(([id]) => id === tab)?.[1] || "");
  const known = $derived(!!run && !!$agents[run.agent]);
  const bad = $derived(run && known ? invalidChoices({ all: "", roles: run.models || {} }, run.agent) : []);
  // 項目の印（一般・モデル・エージェント・使用量と接続・履歴の詳細）
  const ICON: Record<Tab, string> = {
    display: "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M16 4v4M10 10v4M18 16v4",
    models: "M12 2l8.5 5v10L12 22l-8.5-5V7zM12 22V12M20.5 7L12 12 3.5 7",
    agent: "M12 4v4M6 8h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2zM9.5 13v2M14.5 13v2",
    usage: "M4 4v16h16M8 15l3.5-4 3 3L20 7",
    run: "M12 8v4l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z",
  };

  $effect(() => { if (open && title) title.focus(); });     // 開いたときだけ（項目を変えても欄のフォーカスは動かさない）
  function onKey(ev: KeyboardEvent) {
    if (ev.key === "Escape" && $panel.open) { ev.stopPropagation(); closePanel(); }
  }
</script>

<svelte:document onkeydown={onKey} />

{#if open}
  <div class="panel-scrim" id="panelScrim" onclick={closePanel} aria-hidden="true"></div>
  <div class="setpanel" id="setPanel" role="dialog" aria-modal="true" aria-labelledby="setTitle">
    <nav class="setnav">
      <h2 id="setTitle" tabindex="-1" bind:this={title}>{tab === "run" ? t("settings.runDetail") : t("settings.title")}</h2>
      <div class="settabs" id="setTabs" role="tablist" aria-orientation="vertical" aria-label={t("settings.tabs")}>
        {#each tabs as [id, label] (id)}
          <button type="button" role="tab" data-tab={id} aria-selected={tab === id} onclick={() => setTab(id)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICON[id]}/></svg><span>{label}</span>
          </button>
        {/each}
      </div>
    </nav>
    <section class="setmain">
      <header>
        <h3>{heading}</h3>
        <button type="button" id="setClose" aria-label={t("settings.close")} onclick={closePanel}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
        </button>
      </header>
      <div class="pbody" id="setBody">
        {#if $panel.notice}<p class="notice" role="status">{$panel.notice}</p>{/if}
        {#if tab === "agent"}<AgentTab />
        {:else if tab === "models"}<ModelsTab />
        {:else if tab === "display"}<DisplayTab />
        {:else if tab === "usage"}<UsageTab />
        {:else if tab === "run" && run}<RunDetail {run} />
        {/if}
      </div>
      {#if tab === "run" && run}
        <footer class="pfoot" id="setFoot">
          {#if bad.length}<p class="notice warn">{t("settings.badRoles")}:{#each bad as b (b)}<br>{b}{/each}</p>{/if}
          <div class="fbtns"><button type="button" class="primary" id="useRun" disabled={!known} onclick={() => useRun(run)}>{t("settings.useRun")}</button></div>
          <p class="since">{known ? t("settings.useRunHint") : t("settings.agentDown")}</p>
        </footer>
      {/if}
    </section>
  </div>
{/if}
