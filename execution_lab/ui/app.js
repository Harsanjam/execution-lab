"use strict";

const experiment = JSON.parse(document.getElementById("experiment").textContent);
const $ = (id) => document.getElementById(id);
const names = experiment.names;
const strategies = ["learned", "twap", "volume", "liquidity"];
const colors = {learned: "#006b57", twap: "#336caa", volume: "#b35b32", liquidity: "#76598c"};
const dashes = {learned: [], twap: [6, 4], volume: [2, 3], liquidity: [9, 3, 2, 3]};
const timeFmt = new Intl.DateTimeFormat("en-GB", {timeZone: "America/Toronto", hour: "2-digit", minute: "2-digit"});
const quantity = (value) => value.toLocaleString("en-US");
const fixed = (value, places = 2) => value.toFixed(places);
const bp = (value) => fixed(value) + " bp";
const price = (value, places = 4) => "$" + fixed(value, places);
const clock = (iso) => timeFmt.format(new Date(iso));
const signed = (value) => (value > 0 ? "+" : "") + fixed(value);
let selected = "learned";
let current;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function row(cells, highlight = false) {
  const tr = element("tr", undefined, highlight ? "hot" : "");
  cells.forEach((value) => tr.append(element("td", value)));
  return tr;
}

function makeLegends() {
  for (const key of strategies) {
    const button = element("button", undefined, "legend");
    button.type = "button";
    button.dataset.key = key;
    button.setAttribute("aria-pressed", String(selected === key));
    const swatch = element("span", undefined, "swatch");
    swatch.style.setProperty("--swatch", colors[key]);
    button.append(swatch, document.createTextNode(names[key]));
    button.addEventListener("click", () => { selected = key; renderCase(); });
    $("legends").append(button);
  }
}

function drawSchedule() {
  const canvas = $("schedule");
  if (!current || !canvas.clientWidth) return;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  const pixelRatio = Math.min(window.devicePixelRatio || 1, 3);
  canvas.width = Math.round(w * pixelRatio);
  canvas.height = Math.round(h * pixelRatio);
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.scale(pixelRatio, pixelRatio);
  const left = 44, right = w - 26, top = 16, bottom = h - 29;
  // Index -1 is the pre-decision zero, to separate it from the first fill.
  const x = (i) => left + (right - left) * (i + 1) / current.market.length;
  const y = (fraction) => bottom - fraction * (bottom - top);
  ctx.font = "11px ui-monospace, monospace";
  ctx.lineWidth = 1;
  ctx.setLineDash([]);
  for (const level of [0, .25, .5, .75, 1]) {
    ctx.strokeStyle = "#dce3db";
    ctx.beginPath(); ctx.moveTo(left, y(level)); ctx.lineTo(right, y(level)); ctx.stroke();
    ctx.textAlign = "right"; ctx.fillStyle = "#536961"; ctx.fillText(Math.round(level * 100) + "%", left - 6, y(level) + 3);
  }
  ctx.textAlign = "center";
  for (const idx of [0, 3, 7, 11]) ctx.fillText(clock(current.market[idx].time), x(idx), bottom + 17);
  const step = Number($("step").value);
  ctx.strokeStyle = "#6e887b";
  ctx.setLineDash([2, 3]);
  ctx.beginPath(); ctx.moveTo(x(step), top); ctx.lineTo(x(step), bottom); ctx.stroke();
  const order = [...strategies.filter((s) => s !== selected), selected];
  for (const key of order) {
    const fills = current.strategies[key].fills;
    ctx.strokeStyle = colors[key]; ctx.lineWidth = key === selected ? 3.2 : 1.7;
    ctx.setLineDash(dashes[key]); ctx.beginPath(); ctx.moveTo(x(-1), bottom);
    let previous = 0;
    fills.forEach((fill, i) => {
      const fraction = 1 - fill.remaining / current.shares;
      ctx.lineTo(x(i), y(previous)); ctx.lineTo(x(i), y(fraction)); previous = fraction;
    });
    ctx.stroke();
  }
  const at = current.strategies[selected].fills[step];
  ctx.setLineDash([]); ctx.beginPath(); ctx.arc(x(step), y(1 - at.remaining / current.shares), 4, 0, 2 * Math.PI);
  ctx.fillStyle = colors[selected]; ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.stroke();
}

function decision() {
  const pos = Number($("step").value);
  const quote = current.market[pos], fill = current.strategies[selected].fills[pos];
  const et = clock(quote.time) + " ET";
  $("step-output").textContent = (pos + 1) + " / " + current.market.length;
  $("step").setAttribute("aria-valuetext", "Decision " + (pos + 1) + " at " + et);
  $("clock").textContent = et;
  $("selected-strategy").textContent = names[selected];
  $("child-size").textContent = quantity(fill.shares);
  $("half-spread").textContent = quantity(fill.what_if.half_spread_shares);
  $("double-depth").textContent = fill.what_if.double_depth_shares === null ? "Out of range" : quantity(fill.what_if.double_depth_shares);
  $("decision-data").replaceChildren();
  const values = [
    ["Remaining after fill", quantity(fill.remaining) + " shares"],
    ["Quoted spread", bp(quote.spread_bps)],
    [current.side === "buy" ? "Available at ask" : "Available at bid",
      quantity(current.side === "buy" ? quote.ask_size : quote.bid_size) + " shares"],
    ["Simulated fill price", fill.fill === null ? "No fill" : price(fill.fill)],
  ];
  for (const [label, value] of values) {
    const pair = element("div");
    pair.append(element("dt", label), element("dd", value)); $("decision-data").append(pair);
  }
  for (const [i, tr] of [...$("ledger").children].entries()) tr.classList.toggle("hot", i === pos);
  drawSchedule();
}

function renderCase() {
  const key = [$("regime").value, $("seed").value, $("side").value, $("size").value].join("/");
  current = experiment.cases[key];
  const result = current.strategies[selected];
  const summary = result.summary;
  document.querySelectorAll("button.legend").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.key === selected)));
  $("cost-caption").textContent = names[selected] + " · " + (current.side === "buy" ? "Buy " : "Sell ") +
    quantity(current.shares) + " shares · arrival midprice " + price(current.arrival_mid, 2);
  $("shortfall").textContent = bp(summary.shortfall_bps);
  $("saving").textContent = bp(current.strategies.twap.summary.shortfall_bps - summary.shortfall_bps);
  $("avg-fill").textContent = price(summary.average_fill);
  $("cost-breakdown").replaceChildren();
  for (const [label, val] of [["Market timing", summary.timing_bps], ["Spread", summary.spread_bps], ["Impact", summary.impact_bps]]) {
    const part = element("span", label + " "); part.append(element("b", signed(val) + " bp")); $("cost-breakdown").append(part);
  }
  $("ledger-strategy").textContent = names[selected];
  $("ledger").replaceChildren(...result.fills.map((fill, i) => {
    const q = current.market[i];
    return row([clock(q.time), price(q.mid), bp(q.spread_bps), quantity(fill.shares),
      fill.fill === null ? "—" : price(fill.fill), quantity(fill.remaining)]);
  }));
  decision();
}

function renderBenchmark() {
  const bench = experiment.benchmark;
  const r = bench.regimes[$("bench-regime").value];
  $("bench-n").textContent = bench.per_regime + " sessions";
  $("seed-range").textContent = "Held-out seeds " + r.first_seed + "–" + r.last_seed;
  $("bench-policies").replaceChildren(...strategies.map((s) =>
    row([names[s], bp(r.policies[s].mean_bps), bp(r.policies[s].p95_bps),
      quantity(Math.round(r.policies[s].mean_final_child_shares)) + " shares"], s === "learned")));
  $("bench-pairs").replaceChildren(...strategies.filter((s) => s !== "learned").map((s) => {
    const v = r.paired[s];
    return row([names[s], signed(v.mean_bps) + " bp", signed(v.ci_low) + " to " + signed(v.ci_high) + " bp",
      fixed(v.win_rate * 100, 1) + "%"]);
  }));
  const rule = r.paired.liquidity;
  if (rule.ci_low <= 0 && rule.ci_high >= 0) {
    $("finding").textContent = "Against the liquidity rule, the interval includes zero. These sessions do not resolve which policy is cheaper on average.";
  } else {
    $("finding").textContent = "The learned policy was " + (rule.mean_bps > 0 ? "cheaper" : "more expensive") +
      " than the liquidity rule by " + bp(Math.abs(rule.mean_bps)) + " on average in these simulated sessions.";
  }
}

function showView() {
  const requested = location.hash.slice(1);
  const active = ["replay", "benchmark", "method"].includes(requested) ? requested : "replay";
  document.querySelectorAll("[data-view]").forEach((a) => {
    if (a.dataset.view === active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  for (const view of ["replay", "benchmark", "method"]) $("view-" + view).hidden = view !== active;
  if (active === "replay") drawSchedule();
}

function exportCSV() {
  const lines = [["source", "side", "order_shares", "strategy", "step", "time", "child_shares", "fill_price", "remaining_shares"]];
  for (const key of strategies) {
    current.strategies[key].fills.forEach((f, i) => lines.push([
      current.source, current.side, current.shares, key, i + 1, current.market[i].time, f.shares, f.fill ?? "", f.remaining,
    ]));
  }
  const csv = lines.map((r) => r.join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob([csv], {type: "text/csv;charset=utf-8"}));
  const link = element("a"); link.href = url; link.download = "fills-" + current.source.split("/").slice(1).join("-") +
    "-" + current.side + "-" + current.shares + ".csv";
  document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

makeLegends();
for (const id of ["regime", "side", "size", "seed"]) $(id).addEventListener("change", renderCase);
$("step").addEventListener("input", decision);
$("bench-regime").addEventListener("change", renderBenchmark);
$("export").addEventListener("click", exportCSV);
window.addEventListener("hashchange", showView);
window.addEventListener("resize", drawSchedule);
$("release").textContent = "v" + experiment.version;
$("model-id").textContent = "Policy " + experiment.benchmark.policy_sha256.slice(0, 12);
renderCase(); renderBenchmark(); showView();
