<!-- 設定のパネルの「モデル」: 使うモデル（ローカルか API）・役割ごとの選択（畳む）・モデルを足す・使用量（畳む）。
     外部に送るなら料金とともに知らせる -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { agents, catalog } from "../../stores/state.ts";
  import { editDraft, panel } from "../../panels/settings.ts";
  import { mTitle, modelOf, priceText, resolveModels, roleDefault, roleList, whyNot } from "../../panels/models.ts";
  import StatusDot from "./StatusDot.svelte";
  import KeysTab from "./KeysTab.svelte";
  import StatusTab from "./StatusTab.svelte";
  import { modelStatus } from "../../stores/state.ts";
  import { fmtUsd } from "../../panels/models.ts";

  const draft = $derived($panel.draft!);
  const choice = $derived(draft.models);
  const roles = $derived.by(() => { void $agents; return roleList(draft.agent); });
  const rows = $derived.by(() => { void $catalog; return resolveModels(choice, draft.agent).rows; });
  const defaultIds = $derived.by(() => { void $catalog; return [...new Set(roles.map((r) => roleDefault(r.role)))]; });
  // 役割ごとに選ばないとき使うモデル（上の選択か、役割の既定）
  const inherited = $derived.by(() => { void $catalog; return Object.fromEntries(resolveModels({ all: choice.all, roles: {} }, draft.agent).rows.map((r) => [r.role, r.id])); });
  const external = $derived(rows.filter((r) => modelOf(r.id)?.external));
  const all = (id: string) => editDraft((d) => { d.models.all = id; });
  function setRole(role: string, id: string) {
    editDraft((d) => { if (id) d.models.roles[role] = id; else delete d.models.roles[role]; });
  }
</script>

{#if !$catalog}
  <p class="note">{t("models.gwDown")}</p>
{:else if !roles.length}
  <p class="note">{t("models.none")}</p>
{:else}
  <h4>{t("models.use")}</h4>
  <div class="opts">
    <button type="button" class="opt" class:on={!choice.all} data-all="" aria-pressed={!choice.all} onclick={() => all("")}>
      <span class="ot">{t("models.default")}</span>
      <span class="os">{defaultIds.length === 1 ? t("models.defaultOne", { name: mTitle(defaultIds[0]) }) : t("models.defaultPerRole")}</span>
    </button>
    {#each $catalog.models as m (m.id)}
      {@const why = whyNot(m, roles)}
      <button type="button" class="opt" class:on={choice.all === m.id} data-all={m.id} aria-pressed={choice.all === m.id} disabled={!!why}
        onclick={() => all(m.id)}>
        <span class="ot"><StatusDot id={m.id} />{m.title}{#if m.external}<span class="ext">{t("models.external")}</span>{/if}</span>
        <span class="os">{why ? t("models.cannot", { why }) : `${m.external ? t("models.external") : t("models.local")} · ${priceText(m)}`}</span>
      </button>
    {/each}
  </div>
  {#if roles.length > 1}
    <details class="fold" id="roleChoices" open={Object.keys(choice.roles).length > 0}>
      <summary>{t("models.perRole")}{#if Object.keys(choice.roles).length}<span class="badge">{Object.keys(choice.roles).length}</span>{/if}</summary>
      {#each rows as r (r.role)}
        <label class="rrow"><span>{r.title}{#if r.needs.length}<small>{t("models.needs", { needs: r.needs.join(t("list.sep")) })}</small>{/if}</span>
          <select data-role={r.role} onchange={(e) => setRole(r.role, (e.currentTarget as HTMLSelectElement).value)}>
            <option value="">{t("models.sameAsAbove", { name: mTitle(inherited[r.role]) })}</option>
            {#each $catalog.models as m (m.id)}
              {@const why = whyNot(m, [r])}
              <option value={m.id} selected={choice.roles[r.role] === m.id} disabled={!!why}>{m.title}{m.external ? t("model.externalMark") : ""}{why ? ` (${t("models.cannot", { why })})` : ""}</option>
            {/each}
          </select>
        </label>
        {#if r.why}<p class="since warn">{t("models.unusable", { name: mTitle(r.asked), why: r.why })}</p>{/if}
      {/each}
    </details>
  {/if}
  {#if external.length}
    <p class="note warn">{t("models.sendWarn", { names: [...new Set(external.map((r) => mTitle(r.id)))].join(t("list.sep")), prices: [...new Set(external.map((r) => `${mTitle(r.id)} ${priceText(modelOf(r.id))}`))].join(" / ") })}</p>
  {/if}
{/if}

<h4>{t("models.add")}</h4>
<KeysTab />

<!-- 使用量と費用。要約だけ出し、表は畳む -->
<details class="fold" id="usage">
  <summary>{t("models.usage")}{#if $modelStatus.data}<span class="sum mono">{t("models.today", { usd: fmtUsd($modelStatus.data.spend?.today_usd || 0) })}</span>{/if}</summary>
  <StatusTab part="models" />
</details>
