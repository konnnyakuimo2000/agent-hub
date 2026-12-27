<!-- 設定のパネルの「使用量と接続」: モデルごとの呼び出し・費用・上限と、エージェント（とそれが使う検索など）の接続の確認 -->
<script lang="ts">
  import { t } from "../../i18n/index.ts";
  import { modelStatus } from "../../stores/state.ts";
  import { refreshStatus } from "../../panels/settings.ts";
  import { fmtUsd } from "../../panels/models.ts";
  import StatusTab from "./StatusTab.svelte";
</script>

<div class="sgroup" id="usage">
  <p class="sgh">{t("models.usage")}{#if $modelStatus.data}<span class="sum mono" id="usageToday">{t("models.today", { usd: fmtUsd($modelStatus.data.spend?.today_usd || 0) })}</span>{/if}</p>
  <StatusTab part="models" />
</div>
<div class="sgroup" id="agentChecks">
  <p class="sgh">{t("status.connTitle")}</p>
  <StatusTab part="agent" />
</div>
<div class="fbtns"><button type="button" class="sbtn" id="recheck" onclick={refreshStatus}>{t("status.recheck")}</button></div>
