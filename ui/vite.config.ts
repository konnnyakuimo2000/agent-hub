// 画面のビルド。できたファイルはハブが /ui で配る場所（hub/src/agenthub/ui_dist/）に出す（git の外）。
// 開発中は `npm run dev`（http://localhost:5173/ui/）。/api はゲートウェイ（8100）へ渡す。
// 部品のテストは `npm test`（Vitest・jsdom。src/**/*.test.ts）。CI でも動かす（.github/workflows/ci.yml）
//
// PWA（.claude/webui-framework-and-app-plan.md 第 1 段）: アプリの情報（manifest.webmanifest）と Service Worker（sw.js）を作る。
// - Service Worker が覚えるのは、ビルドした画面のファイルだけ。/api とイベントの流れ（SSE）は覚えず、毎回ゲートウェイに聞く
//   （古い調査の状態を出さないため）
// - 新しい版が届いても勝手に読み直さない（調査の途中で画面が変わらないように）。画面に「再読み込み」を出す（components/UpdateNotice）
// - Service Worker は HTTPS か localhost でしか動かない（チームの LAN からは Caddy の HTTPS の入口を通す。docs/setup.md）
//
// デスクトップアプリ（--mode desktop。webui/src-tauri が使う）: 画面をアプリの中の / に置き（dist-desktop/）、
// Service Worker は作らない（アプリが画面を持つため）。API はつなぐ先（core/api.ts）へ
import { defineConfig } from "vitest/config";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { VitePWA } from "vite-plugin-pwa";


export default defineConfig(({ mode }) => ({
  base: mode === "desktop" ? "/" : "/ui/",
  plugins: [
    svelte(),
    VitePWA({
      disable: mode === "desktop",          // 作らない（app.ts の registerSW は何もしない形のまま使える）
      registerType: "prompt",
      injectRegister: false,              // 登録は app.ts（新しい版の知らせを画面に出すため）
      includeAssets: ["logo.svg", "sw-notify.js"],
      includeManifestIcons: false,          // アプリのアイコンと情報は覚えない（ハブが HUB_ICONS・HUB_TITLE で替えられるように、毎回ハブに聞く）
      // アプリの情報は public/manifest.webmanifest（ハブが HUB_TITLE で名前を替えて配る。Service Worker には覚えさせない）
      manifest: false,
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,png,webmanifest}"],
        navigateFallback: "/ui/index.html",
        navigateFallbackDenylist: [/^\/api\//, /plugin-frame\.html/],
        cleanupOutdatedCaches: true,
        manifestTransforms: [async (entries) => ({ manifest: entries.filter((e) => !/(^|\/)(manifest\.webmanifest|icons\/[^/]+\.png)$/.test(e.url)), warnings: [] })],
        importScripts: ["sw-notify.js"],     // 調査の知らせを押したら画面に戻る（panels/notify.ts）
      },
    }),
  ],
  // テストでは Svelte のブラウザ用（mount できる方）を使う
  // @ui/ は調査のプラグイン（plugins/research）が共通の部品を読む名前。テストでも同じに読む
  resolve: { alias: { "@ui/": new URL("./src/", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1") }, ...(process.env.VITEST ? { conditions: ["browser"] } : {}) },
  build: { outDir: mode === "desktop" ? "dist-desktop" : "../hub/src/agenthub/ui_dist", emptyOutDir: true, target: "es2022" },
  server: { fs: { allow: [".."] }, proxy: Object.fromEntries(["/api", "/plugins"].map((p) => [p, { target: process.env.GATEWAY_URL || "http://localhost:8100", changeOrigin: true }])) },
  test: { environment: "jsdom", include: ["src/**/*.test.ts"], setupFiles: ["src/test-setup.ts"] },
}));
