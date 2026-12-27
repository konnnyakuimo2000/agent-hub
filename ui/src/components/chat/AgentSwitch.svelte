<!-- チャットの頭の行の、次の依頼のエージェントを選ぶメニュー。
     エージェントは足せるので、数に依らない一覧のメニューにする（版の札だけの切り替えにはしない）。
     選んだものは次の依頼に効き、設定のパネルの「エージェント」と同じ値（どちらで変えても両方に映る）。
     調査が動いている・答えを待っている間は替えられない。末尾の「エージェントを足す」は設定のエージェントの欄を開く。
     部品は名乗り（名前・説明・段・裏処理か）だけを見て出し分け、id で分けない -->
<script lang="ts">
  import { tick } from "svelte";
  import { t } from "../../i18n/index.ts";
  import { agents, live, nextAgent } from "../../stores/state.ts";
  import { openPanel, switchable, switchAgent } from "../../panels/settings.ts";

  const list = $derived(switchable(Object.values($agents)));
  const current = $derived($agents[$nextAgent]);
  const busy = $derived($live.state !== "" || !!$live.waitingRun);
  let open = $state(false);
  let root: HTMLElement | undefined = $state();

  function pick(id: string): void {
    open = false;
    if (id !== $nextAgent) switchAgent(id);
  }
  async function addAgent(): Promise<void> {
    open = false;
    openPanel("agent");
    await tick();
    requestAnimationFrame(() => {
      const b = document.getElementById("agentAddOpen");
      if (b && b.getAttribute("aria-expanded") !== "true") b.click();
    });
  }
  function outside(ev: MouseEvent): void { if (open && root && !root.contains(ev.target as Node)) open = false; }
  function esc(ev: KeyboardEvent): void { if (open && ev.key === "Escape") { open = false; root?.querySelector<HTMLButtonElement>(".agentbtn")?.focus(); } }
</script>

<svelte:window onclick={outside} onkeydown={esc} />

{#if list.length}
  <div class="agentpick" bind:this={root}>
    <button type="button" class="agentbtn" id="agentBtn" aria-haspopup="menu" aria-expanded={open}
      title={t("agent.next")} onclick={() => { open = !open; }}>
      <span class="nm">{current?.name || $nextAgent}</span>
      <svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"/></svg>
    </button>
    {#if open}
      <div class="agentmenu" role="menu" aria-label={t("agent.next")}>
        {#each list as a (a.id)}
          {@const on = a.id === $nextAgent}
          <button type="button" role="menuitemradio" aria-checked={on} data-agent={a.id}
            disabled={!a.ok || (busy && !on)}
            title={a.ok ? (busy && !on ? t("agent.busy", { name: a.name }) : t("agent.use", { name: a.name })) : t("agent.down", { name: a.name })}
            onclick={() => pick(a.id)}>
            <span class="check" aria-hidden="true">{on ? "✓" : ""}</span>
            <span class="body">
              <span class="nm">{a.name}{a.ok ? "" : ` (${t("agent.offline")})`}</span>
              {#if a.description}<span class="desc">{a.description}</span>{/if}
            </span>
          </button>
        {/each}
        <hr>
        <button type="button" role="menuitem" class="add" id="agentMenuAdd" onclick={addAgent}>
          <span class="check" aria-hidden="true">＋</span><span class="body"><span class="nm">{t("agent.addMenu")}</span></span>
        </button>
      </div>
    {/if}
  </div>
{/if}
