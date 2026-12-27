<!-- 設定の「エージェント」の下: つないでいるエージェントの一覧と、URL で足す・外す（README.md）。
     ゲートウェイ（Hub）が名乗り（GET /agent/v1/manifest）を読んで確かめてから足す。設定ファイルのものは外せない -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { api } from "../../core/api.ts";
  import { agents } from "../../stores/state.ts";
  import { hooks } from "../../panels/settings.ts";

  let url = $state(""), key = $state(""), busy = $state(false), problem = $state(""), message = $state(""), adding = $state(false);
  const list = $derived(Object.values($agents).filter((a) => !a.background || a.removable));

  async function add() {
    if (!url.trim()) { problem = t("agents.enterUrl"); return; }
    busy = true; problem = ""; message = "";
    try {
      const a = await api("/api/agents", { url: url.trim(), key: key.trim() });
      message = t("agents.added", { name: a.name }); url = ""; key = ""; adding = false;
      await hooks.reloadAgents();
    } catch (err) { problem = (err as Error).message; }
    busy = false;
  }
  async function remove(id: string, name: string) {
    if (!window.confirm(t("agents.confirmRemove", { name }))) return;
    try { await api(`/api/agents/${encodeURIComponent(id)}`, undefined, "DELETE"); message = t("agents.removed", { name }); problem = ""; }
    catch (err) { problem = (err as Error).message; }
    await hooks.reloadAgents();
  }
</script>

<p class="sgh">{t("agents.title")}<small>{t("agents.note")}</small></p>
{#if list.length}
  <div class="slist" id="agentList">
    {#each list as a (a.id)}
      <div class="srow">
        <div class="slabel"><span><i class="dot {a.ok ? 'ok' : 'ng'}"></i>{a.name}</span><small class="mono">{a.url || a.id}</small></div>
        {#if a.removable}<button type="button" class="linkbtn" data-remove-agent={a.id} onclick={() => remove(a.id, a.name)}>{t("attach.remove")}</button>{/if}
      </div>
    {/each}
  </div>
{:else}
  <p class="note">{t("agents.none")}</p>
{/if}
<!-- 足す欄は、押してから出す -->
<div class="fbtns addsrc"><button type="button" class="sbtn" id="agentAddOpen" aria-expanded={adding} onclick={() => { adding = !adding; problem = ""; }}>＋ {t("agents.addOpen")}</button></div>
{#if adding}
<div class="keyrow">
  <input type="url" id="agentUrl" autocomplete="off" spellcheck="false" placeholder="http://localhost:8110" aria-label={t("agents.url")} bind:value={url}>
</div>
<div class="keyrow">
  <input type="password" id="agentKey" autocomplete="off" spellcheck="false" placeholder={t("local.keyOptional")} aria-label={t("agents.key")} bind:value={key}>
  <button type="button" id="agentAdd" disabled={busy} onclick={add}>{busy ? t("connect.checking") : t("agents.add")}</button>
</div>
<p class="since">{t("agents.hint")}</p>
{/if}
{#if problem}<p class="notice warn" role="alert">{problem}</p>{/if}
{#if message}<p class="notice" role="status">{message}</p>{/if}
