// 画面の印（ハブの HUB_LOGO の SVG）を、左上に入れてよい形にする: スクリプト・外への読み込み・リンクを取り除く
export function cleanSvg(text: string): SVGSVGElement | null {
  const svg = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
  if (!(svg instanceof SVGSVGElement)) return null;
  svg.querySelectorAll("script, foreignObject, iframe, image, use, a, style").forEach((el) => el.remove());
  for (const el of [svg, ...svg.querySelectorAll("*")]) {
    for (const a of [...el.attributes]) {
      if (/^on/i.test(a.name) || /href$/i.test(a.name) || /url\(/i.test(a.value) || /javascript:/i.test(a.value)) el.removeAttribute(a.name);
    }
  }
  return svg;
}
