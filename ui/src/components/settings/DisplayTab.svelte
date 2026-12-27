<!-- 設定のパネルの「一般」: 色（ライト・ダーク）・言語・作業の知らせ（OS の通知）・ペインの幅を既定に戻す。1 行ずつ -->
<script lang="ts">
  import { LANGS, lang, setLang, t } from "../../i18n/index.ts";
  import type { Lang } from "../../i18n/index.ts";
  import { setNotice } from "../../panels/settings.ts";
  import { resetWidths, widthsText } from "../../panels/layout.ts";
  import { notifyState, setNotify } from "../../panels/notify.ts";
  import { THEMES, setTheme, theme } from "../../core/theme.ts";

  let text = $state(widthsText());
  function reset() { resetWidths(); text = widthsText(); setNotice(t("display.widthsReset")); }
  // 許可を断られた・閉じられたときは、切り替えを戻す（状態が変わらないと、部品は欄を描き直さないため）
  async function toggle(e: Event) {
    const box = e.currentTarget as HTMLInputElement;
    box.checked = (await setNotify(box.checked)) === "on";
  }
  const NOTE: Record<string, string> = {
    on: t("display.notifyOn"),
    off: t("display.notifyNote"),
    denied: t("display.notifyDenied"),
    unsupported: t("display.notifyUnsupported"),
  };
</script>

<div class="sgroup">
  <div class="srow">
    <div class="slabel"><span id="themeLabel">{t("display.theme")}</span></div>
    <div class="seg" role="radiogroup" aria-labelledby="themeLabel">
      {#each THEMES as id (id)}
        <button type="button" role="radio" class="segbtn" class:on={$theme === id} aria-checked={$theme === id}
          data-theme-choice={id} onclick={() => setTheme(id)}>{t(`theme.${id}`)}</button>
      {/each}
    </div>
  </div>
  <div class="srow">
    <div class="slabel"><label for="langSelect">{t("display.language")}</label></div>
    <select id="langSelect" onchange={(e) => setLang((e.currentTarget as HTMLSelectElement).value as Lang)}>
      {#each LANGS as [id, label] (id)}<option value={id} selected={id === lang()}>{label}</option>{/each}
    </select>
  </div>
  <div class="srow">
    <div class="slabel"><label for="notifyToggle">{t("display.notifyToggle")}</label>
      {#if NOTE[$notifyState]}<small>{NOTE[$notifyState]}</small>{/if}</div>
    <input type="checkbox" class="switch" id="notifyToggle" checked={$notifyState === "on"} disabled={$notifyState === "unsupported"}
      onchange={toggle}>
  </div>
  <div class="srow">
    <div class="slabel"><span>{t("display.widths")}</span><small>{t("display.widthsNote")} {text}</small></div>
    <button type="button" class="sbtn" id="resetWidths" onclick={reset}>{t("display.resetWidths")}</button>
  </div>
</div>
