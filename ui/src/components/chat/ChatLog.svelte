<!-- チャットの吹き出し（状態と変え方は panels/chat.ts）。頭には開いている調査のモデル・設定・費用を出す（押すと履歴の詳細） -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { tick } from "svelte";
  import { messages, runMeta, scrollRequest, hooks } from "../../panels/chat.ts";
  import { citer } from "../../core/events.ts";
  import ReportActions from "./ReportActions.svelte";

  let { onMeta }: { onMeta: (button: HTMLElement) => void } = $props();
  let end: HTMLElement | undefined = $state();

  // 下まで送る（入れ物は #chat。この部品はその中身）
  $effect(() => {
    void $scrollRequest;
    tick().then(() => { const box = end?.parentElement; if (box) box.scrollTop = box.scrollHeight; });
  });

  // 出典番号: 押したら、拡張の部品（cite）がその出典を図の中で見せる。拡張がなければ押せない
  function cites(node: HTMLElement, _html?: string) {
    const apply = () => {
      const ext = citer();
      node.querySelectorAll<HTMLButtonElement>(".cite").forEach((b) => { b.disabled = !ext; });
    };
    apply();
    return { update: apply };
  }
  function cite(ev: MouseEvent) {
    const b = (ev.target as Element).closest<HTMLElement>(".cite");
    if (b) citer()?.(+b.dataset.src!);
  }
</script>

{#if $runMeta}
  <!-- 1 行に短く: 応答したモデルと、費用の丸の印（上限に対する割合。数字は title と読み上げに）。
       エージェントの名前・見出しつきの文と設定は title に（押すと履歴の詳細） -->
  {@const frac = $runMeta.limit ? Math.min(1, ($runMeta.usd || 0) / $runMeta.limit) : 0}
  <button type="button" class="runmeta" id="runMeta" onclick={(e) => onMeta(e.currentTarget)}
    title={[$runMeta.agentTitle, $runMeta.modelsTitle, $runMeta.cost, $runMeta.settings, t("chat.metaTitle")].filter(Boolean).join("\n")}>
    {#if $runMeta.models}<span id="runModels" class="models">{$runMeta.models}</span>{/if}
    {#if $runMeta.usd !== undefined}
      <span class="costring" id="runCost" class:warn={frac >= 0.8} class:over={frac >= 1} role="img" aria-label={$runMeta.cost}
        data-frac={frac.toFixed(3)}>
        <svg viewBox="0 0 20 20" aria-hidden="true">
          <circle class="track" cx="10" cy="10" r="7.5"/>
          <circle class="val" cx="10" cy="10" r="7.5" pathLength="100" stroke-dasharray="{(frac * 100).toFixed(2)} 100"
            transform="rotate(-90 10 10)"/>
        </svg>
      </span>
    {/if}
    <svg class="more" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg><span class="sr">{t("chat.more")}</span>
  </button>
{/if}
{#each $messages as m (m.id)}
  {#if m.who === "u"}
    <div class="u">{m.text}{#if m.files?.length}<span class="ufiles">{#each m.files as f (f)}<span>📎 {f}</span>{/each}</span>{/if}</div>
  {:else}
    <div class="a">
      <div class="avatar">{($runMeta?.agent || "A").trim().charAt(0).toUpperCase()}</div>
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (出典番号はボタン。押した場所をここで受ける) -->
      <div class="body" use:cites={m.html} onclick={cite}>
        {#if m.status != null && !m.html}
          <div class="status"><span class="dots"><i></i><i></i><i></i></span><span class="txt">{m.status}</span></div>
        {/if}
        {#if m.html}{@html m.html}{/if}
        {#if m.question}
          <div class="question">{m.question.text}{#if m.question.opts.length}<div class="opts">
            {#each m.question.opts as o (o.label)}
              <button type="button" data-a={o.a} disabled={m.question.readOnly} title={m.question.readOnly ? t("chat.replayNoAnswer") : undefined}
                onclick={() => hooks.sendAnswer(o.a)}>{o.label}</button>
            {/each}
          </div>{/if}</div>
        {/if}
        {#if m.done && m.report}<ReportActions report={m.report} />{/if}
        {#if m.saved}<p class="q saved">{t("chat.saved")}</p>{/if}
      </div>
    </div>
  {/if}
{/each}
<span bind:this={end} hidden></span>
