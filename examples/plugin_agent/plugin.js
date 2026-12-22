// A complete Agent Hub plugin in plain JavaScript (no build step). See docs/plugins.md and plugin-api/index.ts.
// It runs in a sandboxed iframe and talks to the UI only with postMessage.
(function () {
  const send = (m) => window.parent.postMessage(m, "*");
  const ticks = [];                    // every tick of the run (the "event" messages)
  let shown = [];                      // ticks of what is on screen (the "feed" messages)
  let view = "count";

  document.head.insertAdjacentHTML("beforeend", `<style>
    html, body { margin: 0; height: 100%; font: 13px system-ui, sans-serif; color: #222; background: #fafafa; }
    [data-theme="dark"] body { color: #eee; background: #1c1c1c; } [data-theme="dark"] .tick { border-color: #eee; }
    main { padding: 64px 24px 24px; display: flex; flex-wrap: wrap; gap: 10px; }
    .tick { width: 56px; height: 56px; border: 1.5px solid #222; border-radius: 10px; display: grid; place-items: center; font-size: 20px; }
    .tick.cited { outline: 3px solid #e08a00; }
    .list { padding: 64px 24px; }
  </style>`);
  const main = document.createElement("main");
  document.body.appendChild(main);

  function draw() {
    if (view === "count") main.innerHTML = shown.map((n) => `<div class="tick" data-n="${n}">${n}</div>`).join("");
    else main.innerHTML = `<div class="list">${ticks.length} ticks in this run</div>`;
  }

  window.addEventListener("message", (ev) => {
    if (ev.source !== window.parent) return;
    const m = ev.data;
    switch (m.type) {
      case "theme":      // light or dark, as the UI shows it now
        document.documentElement.dataset.theme = m.theme;
        break;
      case "init":       // the agent's manifest, the language, the theme, a key for icons and images
        document.documentElement.dataset.theme = m.theme;
        send({ type: "ready", views: [{ id: "count", label: "Count" }, { id: "total", label: "Total" }], cite: true });
        break;
      case "reset":      // a run was opened (forget: true) or the scope changed
        if (m.forget) ticks.length = 0;
        shown = []; draw();
        break;
      case "batch":
        for (const item of m.items) {
          if (item.e.type !== "tick") continue;
          if (item.type === "event") ticks.push(item.e.n);
          else shown.push(item.e.n);
        }
        draw();
        break;
      case "view": view = m.id === "total" ? "total" : "count"; draw(); break;
      case "cite":       // the user pressed [n] in the report
        main.querySelectorAll(".tick").forEach((el) => el.classList.toggle("cited", el.dataset.n === String(m.n)));
        send({ type: "details", title: `Tick ${m.n}`, kv: [["Ticks so far", String(ticks.length)]] });
        break;
    }
  });
  send({ type: "hello" });
})();
