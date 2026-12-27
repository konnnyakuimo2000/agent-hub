<!-- 「モデルを設定する」の窓。API キーを貼ってモデルを選ぶだけで使えるようにする（README の「モデル」）。
     1. 鍵を貼ると、鍵の形から会社を判別し、その会社のモデル一覧で確かめる（貼ったら自動で。Enter・「確かめる」でも）
     2. おすすめ（新しく・値段が分かり・JSON スキーマに沿える。窓口の keys.recommend）を大きく、残りは探せる一覧に出す
     3. 「このモデルを使う」で、そのモデルを窓口に足して既定にし、このブラウザでもすべての役割に使う
     値段は 既知の値 → 会社の一覧 → OpenRouter の公開の一覧 で埋まる。どこにもなければ、その行で値段を入れるか、
     「値段なしで使う」（費用を数えられず、上限で止まらない）を選ぶ。鍵は窓口だけが持ち、ブラウザには残さない -->
<script lang="ts">
  import { t } from "../i18n/index.ts";
  import { api } from "../core/api.ts";
  import { loadModels, mTitle, setupOpen } from "../panels/models.ts";
  import { useModelEverywhere } from "../panels/settings.ts";

  interface Found { model: string; title: string; capabilities: string[] | null; price?: Record<string, number> | null;
    price_source?: string; context_tokens?: number; recommended?: boolean }
  const SHOW = 120;
  const PREFIX = /^(sk-ant-|sk-or-|AIza|sk-)/;

  let key = $state(""), checked = $state<{ provider_title: string; models: Found[] } | null>(null);
  let busy = $state(""), problem = $state(""), done = $state(""), filter = $state("");
  let prices = $state<Record<string, { in: string; out: string; unpriced: boolean }>>({});
  let input: HTMLInputElement | undefined = $state();
  let timer: ReturnType<typeof setTimeout> | undefined;

  const recommended = $derived(checked ? checked.models.filter((m) => m.recommended) : []);
  const others = $derived(checked ? checked.models.filter((m) => !m.recommended
    && (!filter || (m.model + " " + m.title).toLowerCase().includes(filter.toLowerCase()))) : []);

  $effect(() => { if ($setupOpen) setTimeout(() => input?.focus(), 0); });

  function close() { setupOpen.set(false); reset(); done = ""; }
  function reset() { key = ""; checked = null; busy = ""; problem = ""; filter = ""; prices = {}; clearTimeout(timer); }
  function typed(ev: Event) {                          // 貼った・打ち終わったら自動で確かめる
    clearTimeout(timer); problem = "";
    key = (ev.currentTarget as HTMLInputElement).value;  // bind:value より先に呼ばれることがあるので、欄から読む
    const k = key.trim();
    if (PREFIX.test(k) && k.length >= 20) timer = setTimeout(check, 500);
  }
  async function check() {
    clearTimeout(timer);
    const k = key.trim();
    if (!k || busy) return;
    busy = "check"; problem = ""; checked = null;
    try {
      const r = await api<{ provider_title: string; models: Found[] }>("/api/models/keys/check", { key: k });
      prices = Object.fromEntries(r.models.filter((m) => !priced(m)).map((m) => [m.model, { in: "", out: "", unpriced: false }]));
      checked = r;
    }
    catch (err) { problem = (err as Error).message; }
    busy = "";
  }
  const priced = (m: Found) => !!m.price && m.price.input_per_mtok != null && m.price.output_per_mtok != null;
  async function use(m: Found) {
    let price = m.price || null, unpriced = false;
    if (!priced(m)) {
      const p = prices[m.model];
      if (p.in !== "" && p.out !== "") price = { input_per_mtok: +p.in, output_per_mtok: +p.out };
      else if (p.unpriced) { price = null; unpriced = true; }
      else { problem = t("setup.needPrice"); return; }
    }
    busy = m.model; problem = "";
    try {
      const r = await api<any>("/api/models/keys", { key: key.trim(), default: true, models: [{
        model: m.model, title: m.title, capabilities: m.capabilities ?? ["json_schema"], price: price || {},
        context_tokens: m.context_tokens || 0, ...(unpriced ? { unpriced: true } : {}) }] });
      const id = (r.added || [])[0] || r.default;
      await loadModels();
      if (id) useModelEverywhere(id);
      done = t("setup.done", { name: id ? mTitle(id) : m.title });
      reset();
    } catch (err) { problem = (err as Error).message; busy = ""; }
  }
  const caps = (m: Found) => m.capabilities === null ? [t("setup.capUnknown")]
    : [...(m.capabilities.includes("vision") ? [t("setup.capVision")] : []), ...(m.capabilities.includes("json_schema") ? [t("setup.capJson")] : [])];
  function onKey(ev: KeyboardEvent) { if (ev.key === "Escape" && $setupOpen) { ev.stopPropagation(); close(); } }
</script>

<svelte:document onkeydown={onKey} />

{#snippet card(m: Found, big: boolean)}
  <div class="mcard" class:big data-model={m.model}>
    <div class="mhead">
      <span class="mname">{m.title}</span>
      {#if m.title !== m.model}<span class="mid mono">{m.model}</span>{/if}
    </div>
    <div class="mmeta">
      {#if priced(m)}
        <span>{t("setup.price", { input: m.price!.input_per_mtok, output: m.price!.output_per_mtok })}</span>
        {#if m.price_source === "public"}<span class="src">{t("setup.priceSourcePublic")}</span>{/if}
      {:else}
        <span class="warn">{t("setup.noPrice")}</span>
      {/if}
      {#each caps(m) as c (c)}<span class="cap">{c}</span>{/each}
    </div>
    {#if !priced(m)}
      {@const p = prices[m.model]}
      <div class="mprice">
        <span>{t("setup.enterPrice")}</span>
        <label>{t("setup.in")} $<input type="number" min="0" step="any" data-in={m.model} bind:value={p.in} disabled={p.unpriced}></label>
        <label>{t("setup.out")} $<input type="number" min="0" step="any" data-out={m.model} bind:value={p.out} disabled={p.unpriced}></label>
        <label class="unp"><input type="checkbox" data-unpriced={m.model} bind:checked={p.unpriced}>{t("setup.unpriced")}</label>
      </div>
    {/if}
    <button type="button" class="primary usebtn" data-use={m.model} disabled={!!busy} onclick={() => use(m)}>
      {busy === m.model ? t("setup.using") : t("setup.use")}</button>
  </div>
{/snippet}

{#if $setupOpen}
  <div class="setupscrim" onclick={close} aria-hidden="true"></div>
  <div class="setupwin" id="modelSetup" role="dialog" aria-modal="true" aria-labelledby="setupTitle">
    <header>
      <h2 id="setupTitle">{t("setup.title")}</h2>
      <button type="button" class="x" aria-label={t("common.close")} onclick={close}>✕</button>
    </header>
    <div class="body">
      {#if done}
        <p class="donemsg" role="status">{done}</p>
        <div class="row"><button type="button" class="primary" id="setupStart" onclick={close}>{t("setup.start")}</button>
          <button type="button" onclick={() => { done = ""; }}>{t("setup.other")}</button></div>
      {:else}
        <label class="keylabel" for="setupKey">{t("setup.keyLabel")}</label>
        <div class="row">
          <input type="password" id="setupKey" autocomplete="off" spellcheck="false" placeholder="sk-ant-… / sk-… / AIza… / sk-or-…"
            bind:value={key} bind:this={input} oninput={typed} onkeydown={(e) => { if (e.key === "Enter") check(); }} disabled={busy === "check"}>
          <button type="button" id="setupCheck" disabled={!key.trim() || !!busy} onclick={check}>{busy === "check" ? t("setup.checking") : t("setup.check")}</button>
        </div>
        <p class="hint">{t("setup.keyHint")}</p>
        {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
        {#if checked}
          <p class="detected" role="status">{t("setup.detected", { provider: checked.provider_title })}</p>
          <p class="hint">{t("setup.sent", { provider: checked.provider_title })}</p>
          {#if recommended.length}
            <h3>{t("setup.recommended")}</h3>
            <div class="cards" id="setupRecommended">{#each recommended as m (m.model)}{@render card(m, true)}{/each}</div>
          {/if}
          <h3>{t("setup.all", { n: checked.models.length })}</h3>
          <input type="search" id="setupFilter" placeholder={t("setup.filter")} aria-label={t("setup.filter")} bind:value={filter}>
          <div class="list" id="setupList">
            {#each others.slice(0, SHOW) as m (m.model)}{@render card(m, false)}{/each}
            {#if others.length > SHOW}<p class="hint">{t("setup.more", { n: others.length - SHOW })}</p>{/if}
          </div>
        {/if}
      {/if}
    </div>
  </div>
{/if}

<style>
  .setupscrim { position: fixed; inset: 0; z-index: 94; background: rgb(0 0 0 / .35); }
  .setupwin {
    position: fixed; z-index: 95; left: 50%; top: 50%; transform: translate(-50%, -50%);
    width: min(920px, calc(100vw - 24px)); height: min(86vh, 900px); display: flex; flex-direction: column;
    background: var(--bg); color: var(--ink); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 16px 44px rgb(0 0 0 / .3);
  }
  header { display: flex; align-items: center; justify-content: space-between; padding: 14px 18px; border-bottom: 1px solid var(--line); }
  h2 { margin: 0; font-size: 17px; }
  h3 { margin: 18px 0 8px; font-size: 14px; color: var(--muted); font-weight: 600; }
  .x { border: none; background: none; color: var(--muted); font-size: 16px; cursor: pointer; padding: 4px 8px; border-radius: 6px; }
  .x:hover { background: var(--surface); }
  .body { overflow: auto; padding: 16px 18px 22px; font-size: 14px; }
  .keylabel { display: block; font-weight: 600; margin-bottom: 8px; font-size: 15px; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .row input { flex: 1; min-width: 220px; font: inherit; font-size: 15px; padding: 10px 12px; }
  input { font: inherit; padding: 6px 8px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink); }
  input[type="search"] { width: 100%; box-sizing: border-box; padding: 8px 10px; margin-bottom: 10px; }
  input[type="number"] { width: 6.5em; }
  button { font: inherit; border: 1px solid var(--line); background: var(--surface); color: var(--ink); border-radius: 8px; padding: 8px 14px; cursor: pointer; }
  button.primary { background: var(--ink); color: var(--bg); border-color: var(--ink); }
  button:disabled { opacity: .5; cursor: default; }
  .hint { color: var(--muted); font-size: 12.5px; margin: 8px 0 0; }
  .problem { color: #c0392b; margin: 10px 0 0; }
  .detected { margin: 14px 0 0; font-weight: 600; }
  .donemsg { font-size: 16px; margin: 6px 0 16px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }
  .list { display: grid; gap: 8px; }
  .mcard { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; display: grid; gap: 6px; background: var(--surface);
    grid-template-columns: 1fr auto; align-items: center; }
  .mcard.big { display: flex; flex-direction: column; align-items: stretch; padding: 14px; }
  .mcard > .mhead, .mcard > .mmeta, .mcard > .mprice { grid-column: 1; }
  .mcard:not(.big) > .usebtn { grid-column: 2; grid-row: 1 / span 3; }
  .mcard.big > .usebtn { align-self: flex-start; margin-top: auto; }       /* 3 枚のボタンの高さをそろえる */
  .mcard.big > .mmeta { margin-bottom: 8px; }
  .mhead { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
  .mname { font-weight: 600; font-size: 14.5px; }
  .mcard.big .mname { font-size: 16px; }
  .mid { color: var(--faint); font-size: 12px; }
  .mmeta { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; color: var(--muted); font-size: 12.5px; }
  .cap { border: 1px solid var(--line); border-radius: 999px; padding: 0 8px; font-size: 11.5px; }
  .src { font-size: 11.5px; color: var(--faint); }
  .warn { color: #b9770e; }
  .mprice { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; font-size: 12.5px; color: var(--muted); }
  .mprice .unp { display: flex; gap: 6px; align-items: center; flex-basis: 100%; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  @media (max-width: 640px) { .setupwin { width: 100vw; height: 100dvh; border-radius: 0; } }
</style>
