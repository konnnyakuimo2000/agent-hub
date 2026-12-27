<!-- 設定のパネルの「モデル」: 使うモデルを一覧から 1 つ選ぶ（Codex・Claude Code のモデルの選び方。押せば決まり、その場で保存）。
     役割ごとの選択は畳む。外部に送るなら料金とともに知らせる。下に、つないだもの（API キー・ローカルのサーバー）と足すボタン -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { agents, catalog } from "../../stores/state.ts";
  import { editDraft, panel } from "../../panels/settings.ts";
  import { mTitle, modelOf, priceText, resolveModels, roleDefault, roleList, whyNot } from "../../panels/models.ts";
  import StatusDot from "./StatusDot.svelte";
  import KeysTab from "./KeysTab.svelte";

  const draft = $derived($panel.draft!);
  const choice = $derived(draft.models);
  const roles = $derived.by(() => { void $agents; return roleList(draft.agent); });
  const rows = $derived.by(() => { void $catalog; return resolveModels(choice, draft.agent).rows; });
  const defaultIds = $derived.by(() => { void $catalog; return [...new Set(roles.map((r) => roleDefault(r.role)))]; });
  // 役割ごとに選ばないとき使うモデル（上の選択か、役割の既定）
  const inherited = $derived.by(() => { void $catalog; return Object.fromEntries(resolveModels({ all: choice.all, roles: {} }, draft.agent).rows.map((r) => [r.role, r.id])); });
  const external = $derived(rows.filter((r) => modelOf(r.id)?.external));
  const perRole = $derived(Object.keys(choice.roles).length);
  const all = (id: string) => editDraft((d) => { d.models.all = id; });
  function setRole(role: string, id: string) {
    editDraft((d) => { if (id) d.models.roles[role] = id; else delete d.models.roles[role]; });
  }
  const PROVIDERS: Record<string, string> = { anthropic: "Anthropic", openai: "OpenAI", google: "Google", gemini: "Google", openrouter: "OpenRouter" };
  const where = (m: { provider?: string; external?: boolean }) =>
    m.external ? PROVIDERS[(m.provider || "").toLowerCase()] || t("models.external") : t("models.local");
</script>

{#if !$catalog}
  <p class="note">{t("models.gwDown")}</p>
{:else if !roles.length}
  <p class="note">{t("models.none")}</p>
{:else}
  <div class="sgroup">
    <p class="sgh">{t("models.use")}<small>{t("models.useNote")}</small></p>
    <div class="mlist" role="radiogroup" aria-label={t("models.use")}>
      <button type="button" role="radio" class="opt" class:on={!choice.all} data-all="" aria-checked={!choice.all} onclick={() => all("")}>
        <span class="mmain"><span class="ot">{t("models.default")}</span>
          <span class="os">{defaultIds.length === 1 ? t("models.defaultOne", { name: mTitle(defaultIds[0]) }) : t("models.defaultPerRole")}</span></span>
        <span class="mcheck" aria-hidden="true">{!choice.all ? "✓" : ""}</span>
      </button>
      {#each $catalog.models as m (m.id)}
        {@const why = whyNot(m, roles)}
        {@const on = choice.all === m.id}
        <button type="button" role="radio" class="opt" class:on data-all={m.id} aria-checked={on} disabled={!!why}
          onclick={() => all(m.id)}>
          <span class="mmain">
            <span class="ot"><StatusDot id={m.id} />{m.title}</span>
            <span class="os">{why ? t("models.cannot", { why }) : `${where(m)} · ${priceText(m)}`}</span>
          </span>
          <span class="mcheck" aria-hidden="true">{on ? "✓" : ""}</span>
        </button>
      {/each}
    </div>
    {#if external.length}
      <p class="note ext-note">{t("models.sendWarn", { names: [...new Set(external.map((r) => mTitle(r.id)))].join(t("list.sep")), prices: [...new Set(external.map((r) => `${mTitle(r.id)} ${priceText(modelOf(r.id))}`))].join(" / ") })}</p>
    {/if}
    {#if roles.length > 1}
      <details class="fold" id="roleChoices" open={perRole > 0}>
        <summary>{t("models.perRole")}{#if perRole}<span class="badge">{perRole}</span>{/if}</summary>
        {#each rows as r (r.role)}
          <div class="srow">
            <div class="slabel"><label for="role-{r.role}">{r.title}</label>{#if r.needs.length}<small>{t("models.needs", { needs: r.needs.join(t("list.sep")) })}</small>{/if}</div>
            <select id="role-{r.role}" data-role={r.role} onchange={(e) => setRole(r.role, (e.currentTarget as HTMLSelectElement).value)}>
              <option value="">{t("models.sameAsAbove", { name: mTitle(inherited[r.role]) })}</option>
              {#each $catalog.models as m (m.id)}
                {@const why = whyNot(m, [r])}
                <option value={m.id} selected={choice.roles[r.role] === m.id} disabled={!!why}>{m.title}{m.external ? t("model.externalMark") : ""}{why ? ` (${t("models.cannot", { why })})` : ""}</option>
              {/each}
            </select>
          </div>
          {#if r.why}<p class="since warn">{t("models.unusable", { name: mTitle(r.asked), why: r.why })}</p>{/if}
        {/each}
      </details>
    {/if}
  </div>
{/if}

<div class="sgroup">
  <p class="sgh">{t("models.connected")}<small>{t("models.connectedNote")}</small></p>
  <KeysTab />
</div>
