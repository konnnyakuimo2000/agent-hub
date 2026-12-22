// 画面の色（ライト・ダーク）。既定は OS に合わせる。選んだものは <html data-theme> に書き、style.css がそれで色を決める。
// プラグイン（sandbox の iframe）には、実際に使っている色（light か dark）を送る（core/plugin.ts・app.ts）
import { writable } from "svelte/store";
import { store } from "./api.ts";

export type Theme = "system" | "light" | "dark";
export const THEMES: Theme[] = ["system", "light", "dark"];

const read = (): Theme => { const v = store.get<string>("theme", "system"); return THEMES.includes(v as Theme) ? v as Theme : "system"; };
/** 選んだもの（system・light・dark） */
export const theme = writable<Theme>(read());
const osDark = () => typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;
/** 実際に使っている色 */
export const effectiveTheme = (t: Theme = read()): "light" | "dark" => (t === "system" ? (osDark() ? "dark" : "light") : t);
/** 実際の色が変わったとき（選び直した・OS の設定が変わった）に呼ぶ */
export const shownTheme = writable<"light" | "dark">(effectiveTheme());

function apply(t: Theme): void {
  if (t === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = t;
  shownTheme.set(effectiveTheme(t));
}
export function setTheme(t: Theme): void { store.set("theme", t); theme.set(t); apply(t); }
/** ライトとダークを入れ替える（OS に合わせていたときは、今の色の反対にする） */
export function toggleTheme(): void { setTheme(effectiveTheme() === "dark" ? "light" : "dark"); }

apply(read());
if (typeof matchMedia === "function") matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => apply(read()));
