// Gráficos do Vital: desenhados à mão em SVG, sem bibliotecas.
export const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const n = (v, c = 0) => v == null ? "–" : Number(v).toLocaleString("pt-PT", { minimumFractionDigits: c, maximumFractionDigits: c, useGrouping: true });
export const horas = (m) => m == null ? "–" : `${Math.floor(Math.round(m) / 60)}h${String(Math.round(m) % 60).padStart(2, "0")}`;
export const data = (iso, o = { day: "numeric", month: "short" }) => new Date(iso.length === 10 ? iso + "T12:00" : iso).toLocaleDateString("pt-PT", o);
export const hm = (t) => new Date(t).toLocaleTimeString("pt-PT", { hour: "2-digit", minute: "2-digit" });
export const diaISO = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export function dias(inicio, fim) {
  const s = [];
  for (let d = new Date(inicio + "T12:00"); d <= new Date(fim + "T12:00"); d.setDate(d.getDate() + 1)) s.push(diaISO(d));
  return s;
}

let id = 0;
const degrade = (i, cor) => `<defs><linearGradient id="${i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${cor}" stop-opacity=".45"/><stop offset="1" stop-color="${cor}" stop-opacity="0"/></linearGradient></defs>`;
/** Curva suave que não ultrapassa os pontos medidos. */
function curva(p) {
  let d = `M${p[0][0]} ${p[0][1]}`;
  for (let i = 1; i < p.length; i++) { const [a, b] = [p[i - 1], p[i]], m = (a[0] + b[0]) / 2; d += `C${m} ${a[1]} ${m} ${b[1]} ${b[0]} ${b[1]}`; }
  return d;
}

/** Miniatura sem eixos, para os cartões. `v` pode ter buracos (null). */
export function mini(v, cor, barras = false) {
  const L = 120, A = 36, tem = v.filter((x) => x != null);
  if (!tem.length) return `<svg class="mini" viewBox="0 0 ${L} ${A}" aria-hidden="true"><line x1="0" x2="${L}" y1="${A / 2}" y2="${A / 2}" class="vazia"/></svg>`;
  const min = barras ? 0 : Math.min(...tem), max = Math.max(...tem), amp = max - min || 1;
  const px = (i) => v.length === 1 ? L / 2 : 4 + i * (L - 8) / (v.length - 1), py = (x) => A - 4 - (x - min) / amp * (A - 10);
  if (barras) return `<svg class="mini" viewBox="0 0 ${L} ${A}" preserveAspectRatio="none" aria-hidden="true">${v.map((x, i) => x == null ? "" : `<rect class="sobe" style="--i:${i}" x="${i * L / v.length + 1}" width="${L / v.length - 2}" y="${py(x)}" height="${Math.max(1.5, A - 4 - py(x))}" rx="2" fill="${cor}"/>`).join("")}</svg>`;
  const pts = v.map((x, i) => x == null ? null : [px(i), py(x)]).filter(Boolean), g = `g${++id}`, ult = pts.at(-1);
  return `<svg class="mini" viewBox="0 0 ${L} ${A}" aria-hidden="true">${degrade(g, cor)}${pts.length > 1 ? `<path class="area" d="${curva(pts)}L${ult[0]} ${A}L${pts[0][0]} ${A}z" fill="url(#${g})"/><path class="desenha" pathLength="1" d="${curva(pts)}" stroke="${cor}"/>` : ""}<circle class="pulsa" cx="${ult[0]}" cy="${ult[1]}" r="3.5" fill="${cor}"/></svg>`;
}

/** Anéis concêntricos. `a` = [{v, meta, cor, nome}] de fora para dentro. */
export function aneis(a) {
  return `<svg class="aneis" viewBox="0 0 200 200" role="img" aria-label="${esc(a.map((x) => `${x.nome}: ${x.texto} de ${x.textoMeta}`).join(". "))}">${a.map((x, i) => {
    const r = 90 - i * 19, f = Math.min(1, (x.v || 0) / x.meta);
    return `<circle cx="100" cy="100" r="${r}" class="trilho" stroke="${x.cor}"/>${f > 0 ? `<circle cx="100" cy="100" r="${r}" class="anel" style="--i:${i};--f:${f}" pathLength="1" stroke="${x.cor}" transform="rotate(-90 100 100)"/>` : ""}`;
  }).join("")}</svg>`;
}

/**
 * Gráfico grande: linha ou barras, com faixa do normal, média, leitura ao toque e setas.
 * `pts` = [[x, valor|null]] já por ordem; `rotulo(x)` dá o nome do ponto.
 */
export function grafico(el, { pts, cor, barras = false, faixa = null, marcados = new Set(), fmt, rotulo, eixo, nome, corte = () => false }) {
  const L = Math.max(300, Math.round(el.clientWidth || 360)), A = 230, e = 40, b = 24, tem = pts.map((p, i) => [i, p[1], p[0]]).filter((p) => p[1] != null);
  if (!tem.length) { el.innerHTML = '<p class="vazio">Ainda não há valores neste período.</p>'; return; }
  const vs = tem.map((p) => p[1]).concat(faixa ? [faixa.de, faixa.ate] : []);
  let min = barras ? 0 : Math.min(...vs), max = Math.max(...vs);
  const folga = (max - min) * .12 || 1; max += folga; if (!barras) min -= folga;
  const larg = (L - e) / pts.length, px = (i) => e + (i + .5) * larg, py = (v) => 10 + (A - b - 10) * (1 - (v - min) / (max - min)), base = py(min), g = `g${++id}`;
  let s = degrade(g, cor);
  for (const k of [0, .333, .666, 1]) { const v = min + (max - min) * k; s += `<line class="grade" x1="${e}" x2="${L}" y1="${py(v)}" y2="${py(v)}"/><text x="${e - 7}" y="${py(v) + 4}" text-anchor="end">${eixo ? eixo(v, max - min) : n(v, max - min < 6 ? 1 : 0)}</text>`; }
  if (faixa) s += `<rect class="banda" x="${e}" width="${L - e}" y="${py(faixa.ate)}" height="${py(faixa.de) - py(faixa.ate)}" fill="${cor}"/>`;
  pts.forEach(([x], i) => { if (marcados.has(x)) s += `<rect class="mal" x="${e + i * larg}" width="${larg}" y="10" height="${base - 10}"/>`; });
  if (barras) tem.forEach(([i, v]) => { const w = Math.max(1.5, Math.min(34, larg * .7)), h = Math.max(1.5, base - py(v)), r = Math.min(5, w / 2, h); s += `<path class="sobe" style="--i:${Math.min(i, 30)}" fill="${cor}" d="M${px(i) - w / 2} ${base}v${-(h - r)}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}v${h - r}z"/>`; });
  else { // um valor em falta parte a linha: não se liga o que não se mediu
    const troços = []; let ant = null;
    for (const [i, v, x] of tem) { if (!ant || i - ant.i > 1 || corte(ant.x, x)) troços.push([]); troços.at(-1).push([px(i), py(v)]); ant = { i, x }; }
    for (const t of troços) s += t.length > 1 ? `<path class="area" d="${curva(t)}L${t.at(-1)[0]} ${base}L${t[0][0]} ${base}z" fill="url(#${g})"/><path class="desenha" pathLength="1" d="${curva(t)}" stroke="${cor}"/>` : `<circle cx="${t[0][0]}" cy="${t[0][1]}" r="4" fill="${cor}"/>`;
  }
  const quantos = Math.min(pts.length, L > 600 ? 6 : 3);
  for (let k = 0; k < quantos; k++) { const i = quantos === 1 ? 0 : Math.round(k * (pts.length - 1) / (quantos - 1)); s += `<text x="${px(i)}" y="${A - 5}" text-anchor="${k === 0 && pts.length > 1 ? "start" : k === quantos - 1 && pts.length > 1 ? "end" : "middle"}">${rotulo(pts[i][0], true)}</text>`; }
  el.innerHTML = `<p class="leitura num" aria-live="polite"></p><svg class="grafico" style="height:${A}px" viewBox="0 0 ${L} ${A}" role="img" tabindex="0" aria-label="${esc(nome)}. Use as setas para percorrer.">${s}<g class="mira"></g></svg>`;
  const svg = el.querySelector("svg"), mira = el.querySelector(".mira"), leit = el.querySelector(".leitura");
  let k = tem.length - 1;
  const ver = () => { const [i, v, x] = tem[k]; leit.innerHTML = `<b style="color:${cor}">${esc(fmt(v))}</b> <span class="suave">${esc(rotulo(x))}</span>`; mira.innerHTML = `<line class="cruz" x1="${px(i)}" x2="${px(i)}" y1="10" y2="${base}"/>${barras ? "" : `<circle cx="${px(i)}" cy="${py(v)}" r="6" fill="${cor}" class="alvo"/>`}`; };
  const mover = (ev) => { const r = svg.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * L; k = tem.reduce((m, p, j) => Math.abs(px(p[0]) - x) < Math.abs(px(tem[m][0]) - x) ? j : m, 0); ver(); };
  svg.addEventListener("pointermove", mover); svg.addEventListener("pointerdown", mover);
  svg.addEventListener("keydown", (ev) => { const p = { ArrowLeft: -1, ArrowRight: 1 }[ev.key]; if (p) { ev.preventDefault(); k = Math.min(tem.length - 1, Math.max(0, k + p)); ver(); } });
  ver();
}

export const FASES = [["AWAKE", "Acordado", "var(--f-acordado)"], ["REM", "Sonhos", "var(--f-rem)"], ["LIGHT", "Leve", "var(--f-leve)"], ["DEEP", "Profundo", "var(--f-fundo)"]];
export const faseDe = (t) => t === "RESTLESS" ? "AWAKE" : t === "ASLEEP" ? "LIGHT" : t;

/** As fases da noite ao longo do tempo; tocar num bloco diz a hora e a duração. */
export function hipnograma(noite, alto = true) {
  const t0 = +new Date(noite.inicio), tot = (+new Date(noite.fim) - t0) / 6e4, L = 1000, lin = alto ? 46 : 16, A = lin * 4;
  const linha = (t) => FASES.findIndex((f) => f[0] === faseDe(t));
  let s = "", ant = null, k = 0;
  for (const [tipo, ini, min] of noite.fases) {
    const j = linha(tipo); if (j < 0) continue;
    const x = (new Date(ini) - t0) / 6e4 / tot * L, w = Math.max(3, min / tot * L);
    if (ant && alto) s += `<line class="liga" x1="${x}" x2="${x}" y1="${ant.j * lin + lin / 2}" y2="${j * lin + lin / 2}"/>`;
    s += `<rect class="bloco" style="--i:${k++}" x="${x}" y="${j * lin + lin * .14}" width="${w}" height="${lin * .72}" rx="${alto ? 5 : 2}" fill="${FASES[j][2]}" data-fase="${FASES[j][1]}" data-hora="${hm(ini)}" data-min="${Math.round(min)}"/>`;
    ant = { j };
  }
  return `<svg class="hipno" viewBox="0 0 ${L} ${A}" preserveAspectRatio="none" style="height:${A}px" role="img" aria-label="Fases do sono, das ${hm(noite.inicio)} às ${hm(noite.fim)}">${s}</svg>`;
}
