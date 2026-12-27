// Vital: ecrãs. Sem bibliotecas. Todo o texto que vem de fora passa por esc().
import { lingua } from "./lingua.js";
import { esc, n, horas, data, hm, dias, diaISO, mini, grafico, hipnograma, FASES, faseDe } from "./graficos.js";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const ecra = $("#ecra"), folha = $("#folha");
let exemplo = sessionStorage.exemplo === "1", atual = "hoje", vez = 0, desenhado = "";
// O movimento foi pedido: está ligado mesmo que o sistema peça pouco, e desliga-se nas Definições.
const calmo = () => localStorage.movimento === "nao";
const movimento = (v) => { localStorage.movimento = v ? "" : "nao"; document.documentElement.toggleAttribute("data-parado", !v); };

const T = {
  gota: '<path d="M12 3.500s6 6.300 6 10.500a6 6 0 0 1-12 0c0-4.200 6-10.500 6-10.500z"/>', termometro: '<path d="M10 4a2 2 0 0 1 4 0v10.200a4 4 0 1 1-4 0z"/><path d="M12 9v8"/>',
  folha: '<path d="M5 19c0-9 6-14 15-14 0 10-5 15-12 15a7 7 0 0 1-3-1z"/><path d="M5 19c3-5 6-7 10-9"/>', remedio: '<rect x="3" y="8.500" width="18" height="7" rx="3.500" transform="rotate(-40 12 12)"/><path d="M9.800 9.300l4.500 5.400"/>',
  hoje: '<path d="M3 12h4l2.5-6 4 12 2.5-6h5"/>', sono: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.500 10.500z"/>',
  dados: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>', treino: '<path d="M6 7v10M3 9.5v5M18 7v10M21 9.5v5M6 12h12"/>',
  comida: '<path d="M7 3v7a2 2 0 0 0 4 0V3M9 12v9M17 3c-2 1.500-3 4-3 7h3v11"/>', falar: '<path d="M4 5h16v11H9l-5 4z"/>',
  roda: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  fechar: '<path d="M6 6l12 12M18 6 6 18"/>', mais: '<path d="M12 5v14M5 12h14"/>', menu: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>',
  historico: '<path d="M4 12a8 8 0 1 0 2.4-5.7L4 8.5M4 4v4.5h4.5M12 8v4l3 2"/>', lapis: '<path d="M4 20h4L19 9l-4-4L4 16zM13 7l4 4"/>',
  sino: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>', clip: '<path d="M8 12l6-6a3 3 0 0 1 4 4l-8 8a5 5 0 0 1-7-7l8-8"/>', cura: '<path d="M10 4h4v6h6v4h-6v6h-4v-6H4v-4h6z"/>', enviar: '<path d="M12 19V5M6 11l6-6 6 6"/>', foto: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.500"/>',
  coracao: '<path d="M12 20S3.500 14.800 3.500 8.900A4.400 4.400 0 0 1 12 7.200a4.400 4.400 0 0 1 8.500 1.700C20.500 14.800 12 20 12 20z"/>',
};
const ico = (k, cls = "") => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${T[k]}</svg>`;

// Cada valor tem sempre a mesma cor, em todos os ecrãs.
const M = {
  sono: { nome: "Sono", cor: "var(--c-sono)", barras: true, fmt: horas },
  pulso_repouso: { nome: "Pulso em repouso", curto: "Pulso repouso", cor: "var(--c-pulso)", un: "bpm" },
  variabilidade: { nome: "Variabilidade do pulso", curto: "Variabilidade", cor: "var(--c-vari)", un: "ms" },
  respiracao: { nome: "Respiração a dormir", curto: "Respiração", cor: "var(--c-resp)", un: "por min", c: 1 },
  temperatura: { nome: "Temperatura da pele", curto: "Temperatura", cor: "var(--c-temp)", un: "°C", c: 1, fmt: (v) => (v > 0 ? "+" : "") + n(v, 1) + " °C" },
  oxigenio: { nome: "Oxigénio no sangue", curto: "Oxigénio", cor: "var(--c-oxi)", un: "%" },
  passos: { nome: "Passos", cor: "var(--c-passos)", un: "", barras: true },
  km: { nome: "Distância", cor: "var(--c-passos)", un: "km", c: 1, barras: true },
  kcal: { nome: "Energia gasta", curto: "Energia", cor: "var(--c-temp)", un: "kcal", barras: true },
  esforco: { nome: "Minutos de esforço", curto: "Esforço", cor: "var(--c-esforco)", un: "min", barras: true },
  sedentario: { nome: "Tempo parado", curto: "Parado", cor: "var(--c-temp)", un: "", barras: true, fmt: horas },
  ativo: { nome: "Tempo a mexer", curto: "A mexer", cor: "var(--c-passos)", un: "", barras: true, fmt: horas },
  pisos: { nome: "Pisos subidos", curto: "Pisos", cor: "var(--c-passos)", un: "", barras: true },
  kcal_ativas: { nome: "Energia gasta a mexer", curto: "A mexer (kcal)", cor: "var(--c-temp)", un: "kcal", barras: true },
  peso: { nome: "Peso", cor: "var(--c-vari)", un: "kg", c: 1 },
};
const eixoDe = (m) => ["sono", "sedentario", "ativo"].includes(m) ? (v) => v < 1 ? "0" : v < 90 ? Math.round(v) + "m" : Math.round(v / 60) + "h"
  : m === "passos" ? (v) => v < 1 ? "0" : (v / 1000).toLocaleString("pt-PT", { maximumFractionDigits: 1 }) + "k" : null;
const soValor = (m, v) => v == null ? "–" : ["sono", "sedentario", "ativo"].includes(m) ? horas(v) : m === "temperatura" ? (v > 0 ? "+" : "") + n(v, 1) : n(v, M[m].c || 0);
const comUnidade = (m, v) => M[m].fmt ? M[m].fmt(v) : `${n(v, M[m].c || 0)}${M[m].un ? " " + M[m].un : ""}`;
const conta = (m, v) => `<span data-conta="${v ?? ""}" data-m-conta="${m}">${soValor(m, v)}</span>`;

// ---------- rede
async function api(rota, corpo, cab = {}) {
  const o = { headers: { "X-Vital": "1", ...(exemplo ? { "X-Vital-Exemplo": "1" } : {}), ...cab } };
  if (corpo !== undefined) { o.method = "POST"; o.body = corpo instanceof Blob ? corpo : JSON.stringify(corpo); }
  let r;
  try { r = await fetch(rota, o); } catch { throw new Error("Sem ligação ao servidor. Veja se o Tailscale está ligado."); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.erro || "Algo falhou. Tente outra vez.");
  return d;
}
let tNota;
function nota(t, anular) {
  const el = $("#nota"); el.textContent = t; clearTimeout(tNota);
  if (anular) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = "Anular";
    b.addEventListener("click", () => ocupar(b, async () => { await anular(); nota("Anulado."); await mostrar(); }));
    el.append(b);
  }
  tNota = setTimeout(() => (el.textContent = ""), anular ? 8000 : 5000);
}
async function beber(ml) {
  const r = await api("/api/agua", { ml }); nota(`${ml} ml de água registados.`, () => api("/api/agua/desfazer", { id: r.id })); await mostrar();
}
async function ocupar(b, f) {
  if (b) b.disabled = true;
  try { return await f(); } catch (e) { nota(e.message); } finally { if (b) b.disabled = false; }
}

// ---------- movimento
function contar(raiz) {
  if (calmo()) return;
  for (const el of $$("[data-conta]", raiz)) {
    const fim = Number(el.dataset.conta), m = el.dataset.mConta;
    if (el.dataset.conta === "" || !Number.isFinite(fim) || m === "temperatura") continue;
    const t0 = performance.now(), passo = (t) => {
      const k = Math.min(1, (t - t0) / 900), v = fim * (1 - (1 - k) ** 3);
      el.textContent = soValor(m, k === 1 ? fim : v);
      if (k < 1) requestAnimationFrame(passo);
    };
    requestAnimationFrame(passo);
  }
}

// ---------- folha (detalhe)
function abrir(titulo, html) {
  folha.innerHTML = `<div class="dentro"><div class="cab"><h2 id="folha-titulo">${esc(titulo)}</h2><button class="b redondo" type="button" data-fechar aria-label="Fechar">${ico("fechar")}</button></div>${html}</div>`;
  if (!folha.open) folha.showModal();
  folha.scrollTop = 0;
}
folha.addEventListener("click", (e) => { if (e.target === folha || e.target.closest("[data-fechar]")) folha.close(); });

const EXPLICA = {
  pulso_repouso: "Quantas vezes o coração bate por minuto quando está parado. Sobe com doença, pouco sono, álcool, stress ou treino pesado.",
  variabilidade: "A diferença de tempo entre batimentos. Mais alta costuma ser melhor recuperação. Muda muito de noite para noite: olhe para a tendência.",
  respiracao: "Quantas vezes respira por minuto a dormir. É muito estável, por isso uma subida merece atenção.",
  temperatura: "Diferença entre a pele esta noite e a sua base. Não é febre: para isso use um termómetro.",
  oxigenio: "Oxigénio no sangue a dormir, em média. O pulso engana-se às vezes: um valor baixo confirma-se com um oxímetro de dedo.",
  passos: "Passos contados pela pulseira e pelo telemóvel.", km: "Distância contada a partir dos passos e dos treinos.",
  kcal: "Energia total do dia, incluindo a que o corpo gasta parado. É uma estimativa.", sono: "Tempo a dormir, já com as sestas.",
  esforco: "Minutos com o pulso em zona de esforço. Os mais intensos contam a dobrar.", peso: "Peso registado na app da Google.",
};
const barrasDe = (m) => !!M[m].barras;
function estatisticas(m, vals) {
  if (!vals.length) return "";
  const media = vals.reduce((a, b) => a + b, 0) / vals.length;
  return `<div class="trio">${[["Média", media], ["Mínimo", Math.min(...vals)], ["Máximo", Math.max(...vals)]].map(([t, v]) => `<div><span class="suave pequeno">${t}</span><b class="num">${soValor(m, v)}</b></div>`).join("")}</div>`;
}
async function detalhe(m, quantos = 30) {
  if (!M[m]) return;
  const s = await api(`/api/serie?m=${m}&dias=${quantos}`), nn = s.normal, ds = dias(s.inicio, s.fim);
  const tem = ds.filter((d) => s.valores[d] != null);
  abrir(M[m].nome, `<p class="suave">${EXPLICA[m] || ""}</p>
    <div class="segmentos" role="group" aria-label="Período">${[7, 30, 90].map((d) => `<button type="button" aria-pressed="${d === quantos}" data-periodo="${d}">${d} dias</button>`).join("")}</div>
    <div id="g"></div>${estatisticas(m, tem.map((d) => s.valores[d]))}
    ${nn ? `<p class="suave pequeno">${nn.pronto ? `A faixa é o seu normal: de ${soValor(m, nn.de)} a ${soValor(m, nn.ate)}, visto em ${nn.noites} noites${nn.seguro ? "" : " (ainda provisório)"}.` : `Ainda só tenho ${nn.noites} noites. Preciso de 7 para um primeiro normal.`}</p>` : ""}
    <details><summary>Ver em tabela</summary><table><thead><tr><th scope="col">Dia</th><th scope="col">${esc(M[m].nome)}</th></tr></thead><tbody>${tem.slice().reverse().map((d) => `<tr><td>${data(d, { weekday: "short", day: "numeric", month: "short" })}</td><td class="num">${comUnidade(m, s.valores[d])}</td></tr>`).join("")}</tbody></table></details>`);
  grafico($("#g"), { pts: ds.map((d) => [d, s.valores[d] ?? null]), cor: M[m].cor, barras: barrasDe(m), faixa: nn?.pronto ? nn : null, marcados: new Set(s.doente),
    nome: M[m].nome, fmt: (v) => comUnidade(m, v), rotulo: (d, curto) => data(d, curto ? undefined : { weekday: "long", day: "numeric", month: "long" }),
    eixo: eixoDe(m) });
  $$("[data-periodo]", folha).forEach((b) => b.addEventListener("click", () => ocupar(b, () => detalhe(m, +b.dataset.periodo))));
}

// ---------- pulso
function graficoPulso(el, pts) {
  grafico(el, { pts: pts.map((p) => [p[0], p[2]]), cor: "var(--c-pulso)", nome: "Pulso", fmt: (v) => `${n(v)} bpm`,
    rotulo: (x, curto) => curto ? hm(x) : `${data(x.slice(0, 10))}, ${hm(x)}`, corte: (a, b) => new Date(b) - new Date(a) > 20 * 6e4 });
}

// ---------- ecrã: hoje
function posicao(s) {
  const nn = s.normal;
  if (s.valor == null) return ["sem medição", ""];
  if (!nn.pronto) return ["a aprender", ""];
  if (s.alterado) return [s.valor > nn.centro ? "acima do normal" : "abaixo do normal", "fora"];
  return [s.valor > nn.ate ? "um pouco acima" : s.valor < nn.de ? "um pouco abaixo" : "no seu normal", "ok"];
}
const ha = (iso) => {
  if (!iso) return "–";
  const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 6e4));
  return m < 1 ? "agora" : m < 60 ? `há ${m} min` : m < 1440 ? `há ${Math.floor(m / 60)} h` : data(iso.slice(0, 10));
};
// A hora é a da pulseira: é ela que diz quão frescos estão os números.
const vivo = (h) => h.aparelho?.sincronizado ? `<button type="button" class="vivo ${Date.now() - new Date(h.aparelho.sincronizado) < 15 * 6e4 ? "ligado" : ""}" data-ir="definicoes"><i class="luz"></i>Pulseira ${ha(h.aparelho.sincronizado)}</button>` : "";
const saudacao = () => { const h = new Date().getHours(); return h < 6 || h >= 20 ? "Boa noite" : h < 13 ? "Bom dia" : "Boa tarde"; };
const TIPO = { urgente: "Urgente", medico: "Fale com um médico", atencao: "Atenção", dica: "Dica" };
const TREINO = { nada: "Hoje não treine", leve: "Só treino leve", normal: "Pode treinar" };

// O que a pulseira conta do dia. O dia ainda está a meio.
function cartaoMovimento(d, passos) {
  if (!d) return "";
  const l = [["passos", "Passos", n(passos), "passos"], ["sedentario", "Parado", horas(d.sedentario), "sedentario"], ["ativo", "A mexer", horas(d.ativo), "ativo"],
    ["pisos", "Pisos", n(d.pisos), "pisos"], ["kcal_ativas", "Gasto a mexer", d.kcal_ativas == null ? "–" : `${n(d.kcal_ativas)} kcal`, "kcal_ativas"], ["kcal", "Gasto total", d.kcal == null ? "–" : `${n(d.kcal)} kcal`, "kcal"]]
    .filter(([k]) => d[k] != null);
  return l.length ? `<section class="cartao largo-2" style="--i:3"><div class="cab-sec"><h2>Movimento de hoje</h2><span class="suave pequeno">até agora</span></div>
    <dl class="factos movimento">${l.map(([, nome, v, m]) => `<div><dt><button type="button" data-m="${m}">${nome}</button></dt><dd class="num">${v}</dd></div>`).join("")}</dl></section>` : "";
}
// Uma coisa para fazer agora, por regras fixas. Devolve o bloco a pôr por baixo da frase do estado.
function agoraFazer(h) {
  const g = h.gripe, hora = new Date().getHours(), feitas = h.refeicoes.registadas;
  const um = (texto, botao) => `<div class="agora"><p class="suave pequeno">Agora</p><p><strong>${texto}</strong></p><div class="linha-b">${botao}</div></div>`;
  if (g?.fase === "doente") {
    if (!g.respondeu && hora >= 6 && hora < 15) return um("Como acordou?", '<button type="button" class="b forte" data-como="hoje">Dizer como estou</button>');
    const t = hm(new Date().toISOString()), x = g.plano.find((y) => !y.feito && y.hora >= t);
    if (x) return um(`${esc(x.texto)}, às ${x.hora}`, '<button type="button" class="b forte" data-ir="recuperar">Ver o plano</button>');
  }
  if (g && g.fase !== "doente" && !g.respondeu && hora >= 6 && hora < 15) return um("Como se sente hoje?", COMOS.map(([k, t]) => `<button type="button" class="b" data-como="${k}">${t}</button>`).join(""));
  if (h.diario == null && (hora >= 19 || hora < 4)) return um("Marque o seu dia, são 10 segundos", '<button type="button" class="b forte" data-diario>Marcar o dia</button>');
  const falta = [[12, "Pequeno-almoço"], [15, "Almoço"], [22, "Jantar"]].find(([ate, t]) => hora < ate && hora >= ate - (t === "Jantar" ? 3 : 4) && !feitas.includes(t));
  if (falta) return um(`Falta registar o ${falta[1].toLowerCase()}`, '<button type="button" class="b forte" data-foto-agora>Fotografar</button>');
  if (h.agua.bebido < h.agua.meta * Math.min(1, Math.max(0, hora - 8) / 13)) return um("Beba um copo de água", '<button type="button" class="b forte" data-agua="250">Já bebi, 250 ml</button>');
  return "";
}
// Numa frase, se a noite chegou: compara com a meta de sono dele.
const comoFoi = (total, meta) => total >= meta - 30 ? "Dormiu bem" : total >= meta - 90 ? "Dormiu um pouco menos do que precisa" : "Dormiu pouco";
// Um mostrador redondo: a parte cheia, o que se lê no meio, o nome e a palavra que dá o sentido à cor.
function mostrador({ parte, cor, meio, nome, palavra, ir, grande = false }) {
  const f = Math.max(0, Math.min(1, parte || 0));
  return `<button type="button" class="mostrador${grande ? " grande-m" : ""}" data-ir="${ir}" style="--cor:${cor}"${f ? "" : " data-vazio"}>
    <span class="aro"><svg viewBox="0 0 100 100" aria-hidden="true"><circle class="trilho" cx="50" cy="50" r="43"/>${f ? `<circle class="anel" cx="50" cy="50" r="43" pathLength="1" style="--f:${f}" transform="rotate(-90 50 50)"/>` : ""}</svg><b class="num">${meio}</b></span>
    <span class="nome-m">${nome}</span><span class="palavra-m">${palavra}</span></button>`;
}
const COR_FAIXA = { cima: "var(--bem)", meio: "var(--aviso)", baixo: "var(--erro)" };
function mostradorRec(r, ir = "recuperacao") {
  const meio = r.valor != null ? `${r.valor}<small>%</small>` : r.estado === "aprender" ? `${r.noites}<small>/${r.noites_precisas}</small>` : "–";
  return mostrador({ parte: r.valor != null ? r.valor / 100 : r.estado === "aprender" ? r.noites / r.noites_precisas : 0,
    cor: COR_FAIXA[r.faixa] || "var(--acao)", meio, nome: "Recuperação", palavra: r.palavra + (r.provisoria ? " (provisória)" : ""), ir, grande: true });
}
async function hoje() {
  const [h, p] = await Promise.all([api("/api/hoje"), api("/api/painel")]);
  const c = h.corpo, lig = h.ligacao, s = h.sono, ag = h.agua, rec = h.recuperacao, ds = dias(p.inicio, p.fim);
  const porDia = Object.fromEntries(p.dias.map((l) => [l.data, l]));
  const serie14 = (m) => ds.map((d) => porDia[d]?.[m] ?? null);
  const semPulseira = !lig.ligado && !h.exemplo;
  const estado = semPulseira && !c.doente ? { nivel: "ligar", titulo: lig.recusado ? "Ligue a pulseira outra vez" : "Falta ligar a pulseira", texto: "Demora uns minutos e só se faz uma vez." } : c;
  const ult = p.pulso.at(-1), medias = p.pulso.map((x) => x[2]);
  const refeitas = PRINCIPAIS.filter((t) => (h.refeicoes.registadas || []).includes(t)).length;
  const repouso = c.sinais.find((x) => x.id === "pulso_repouso")?.valor;
  const azulejo = (m, nome, valor, legenda, barras, cor = M[m].cor) => `<button type="button" class="cartao azulejo" style="--i:2;--cor:${cor}" data-m="${m}">
    <span class="rot">${nome}</span><span class="grande num">${valor}</span><span class="suave pequeno">${legenda}</span>${serie14(m).filter((v) => v != null).length > 2 ? mini(serie14(m), cor, barras) : ""}</button>`;
  return { html: `
  <header class="cab"><div><p class="suave pequeno">${data(h.data, { weekday: "long", day: "numeric", month: "long" })}</p><h1 class="ola">${saudacao()}</h1></div>
    <button type="button" class="b redondo sino" data-avisos aria-label="Avisos: ${h.avisos.length}">${ico("sino")}${h.avisos.length ? `<b>${h.avisos.length}</b>` : ""}</button></header>
  ${vivo(h)}
  ${(avisosAgora = h.avisos).filter((a) => a.nivel === "urgente" || a.nivel === "medico").map((a) => `<article class="aviso ${a.nivel}"><p class="tipo">${TIPO[a.nivel]}</p><h2>${esc(a.titulo)}</h2><p>${esc(a.texto)}</p>${a.porque && a.porque !== a.texto ? `<p class="suave pequeno">${esc(a.porque)}</p>` : ""}
    <div class="linha-b">${acoesAviso(a)}</div></article>`).join("")}
  <div class="mostradores">
    ${mostrador({ parte: (s?.total || 0) / p.metas.sono, cor: "var(--c-sono)", meio: s?.total ? `${Math.floor(s.total / 60)}h${String(Math.round(s.total % 60)).padStart(2, "0")}` : "–", nome: "Sono", ir: "sono",
      palavra: !s?.total ? "Sem dados" : s.total >= p.metas.sono - 30 ? "Dormiu bem" : s.total >= p.metas.sono - 90 ? "Um pouco curto" : "Dormiu pouco" })}
    ${mostradorRec(rec)}
    ${mostrador({ parte: refeitas / 3, cor: "var(--c-comida)", meio: `${refeitas}/3`, nome: "Comida", palavra: "refeições", ir: "comida" })}
  </div>
  ${s && s.data !== h.data && new Date().getHours() >= 6 ? `<p class="suave pequeno centro">Sono da ${nomeNoite(s.data).toLowerCase()}: a de hoje ainda não chegou.</p>` : ""}
  ${rec.valor != null && rec.dia !== h.data ? `<p class="suave pequeno centro">Recuperação da ${nomeNoite(rec.dia).toLowerCase()}: a de hoje ainda não chegou.</p>` : ""}
  <section class="cartao heroi n-${estado.nivel}" style="--i:0">
    <div class="heroi-txt"><h2 class="estado"><i class="luz"></i>${esc(estado.titulo)}</h2><p>${esc(rec.provisoria && estado.nivel === "aprender" ? "A percentagem de recuperação ainda é provisória. Os avisos de doença só começam às 7 noites." : estado.texto)}</p>
      ${semPulseira ? '<div class="linha-b"><button type="button" class="b forte" data-ligar>Ligar a pulseira</button><button type="button" class="b" data-exemplo>Ver com dados de exemplo</button></div>' : agoraFazer(h)}
      ${h.deitar && !semPulseira && (new Date().getHours() >= 18 || new Date().getHours() < 3) ? `<p class="suave pequeno deitar">Hoje convém deitar às <b class="num">${h.deitar.deitar}</b>.</p>` : ""}</div>
  </section>
  ${cartaoAvisos()}
  ${h.gripe && !["doente", "regresso"].includes(h.gripe.fase) && !h.gripe.respondeu && new Date().getHours() >= 6 && new Date().getHours() < 15 && !semPulseira ? "" : cartaoSaude(h.gripe)}
  <div class="grelha">
    <section class="cartao azulejo" style="--i:1;--cor:var(--c-agua)">
      <span class="rot">Água</span><span class="grande num">${n(ag.bebido / 1000, 2)} L</span><span class="suave pequeno">de ${n(ag.meta / 1000, 1)} L</span>
      <div class="onda"><i style="width:${Math.min(100, ag.bebido / ag.meta * 100)}%"></i></div>
      <div class="copos"><button type="button" class="b forte" data-agua="250" aria-label="Juntar um copo, 250 ml">+250</button><button type="button" class="b" data-agua="500" aria-label="Juntar uma garrafa, 500 ml">+500</button></div>
      ${ag.bebido ? '<button type="button" class="b liso" data-desfazer>Desfazer</button>' : ""}</section>
    ${azulejo("pulso_repouso", "Pulso", repouso == null ? "–" : n(repouso), "bpm em repouso", false)}
    ${azulejo("passos", "Passos", conta("passos", h.passos), `de ${n(p.metas.passos)}`, true)}
    ${azulejo("esforco", "Esforço", `${n(p.esforco7)}`, `min em 7 dias, de ${p.metas.esforco}`, true)}
  </div>
  <div class="grelha">
    <section class="cartao largo-2" style="--i:1">
      <div class="cab-sec"><h2 class="com-ico" style="--cor:var(--c-pulso)">${ico("coracao", "bate")}Pulso, últimas 24 horas</h2>${ult ? `<span class="num suave pequeno">último às ${hm(ult[0])}</span>` : ""}</div>
      ${botaoVivo()}
      ${ult ? `<div class="pulso-agora"><span class="enorme num" style="color:var(--c-pulso)">${n(ult[2])}</span> <span class="suave">bpm</span><span class="suave pequeno num">mín ${n(Math.min(...p.pulso.map((x) => x[1] ?? x[2])))} · média ${n(medias.reduce((a, b) => a + b, 0) / medias.length)} · máx ${n(Math.max(...p.pulso.map((x) => x[3] ?? x[2])))}</span></div><div id="g-pulso"></div>` : '<p class="vazio">Ainda não há pulso nas últimas 24 horas.</p>'}
    </section>
    ${cartaoMovimento(porDia[h.data], h.passos)}
    ${h.manha ? `<section class="cartao largo-2" style="--i:10"><div class="cab-sec"><h2>O que a equipa diz</h2><span class="suave pequeno num">escrito às ${hm(h.manha.quando)}</span></div><p class="texto" style="margin-top:6px">${esc(h.manha.texto)}</p></section>` : ""}
    ${h.semana ? `<section class="cartao largo-2" style="--i:11"><h2>Relatório da semana</h2><p class="texto" style="margin-top:6px">${esc(h.semana.texto)}</p></section>` : ""}
  </div>
  <p class="suave pequeno rodape">${h.sync ? `Atualizado às ${hm(h.sync)}${h.aparelho?.bateria != null ? `. Bateria da pulseira: ${h.aparelho.bateria}%` : ""}.` : ""} Meta de água: ${esc(ag.porque.join(", "))}.</p>`,
    ligar(r) {
      if (ult) graficoPulso($("#g-pulso", r), p.pulso);
      $("[data-aovivo]", r)?.addEventListener("click", () => ocupar(null, pulsoAoVivo));
      $$("[data-agua]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, () => beber(+b.dataset.agua))));
      $("[data-diario]", r)?.addEventListener("click", () => ocupar(null, () => queHouve()));
      $("[data-foto-agora]", r)?.addEventListener("click", () => fotografar());
      $("[data-desfazer]", r)?.addEventListener("click", (e) => ocupar(e.currentTarget, async () => { await api("/api/agua/desfazer", {}); await mostrar(); }));
      $$("[data-visto]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/aviso/visto", { id: +b.dataset.visto }); await mostrar(); })));
      ligarSaude(r);
      $("[data-ligar]", r)?.addEventListener("click", () => ocupar(null, ligarPulseira));
      $("[data-exemplo]", r)?.addEventListener("click", () => ocupar(null, () => porExemplo(true)));
    } };
}

const comLigacoes = (t) => esc(t).replace(/https:\/\/[^\s<]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u.replace(/^https:\/\/(www\.)?/, "").slice(0, 48)}</a>`);

// ---------- versão nova e língua
const VERSAO = $('meta[name="versao"]')?.content;
// ---------- notificações
const podeAvisar = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
const chaveBytes = (s) => Uint8Array.from(atob((s + "=".repeat((4 - s.length % 4) % 4)).replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
let avisosPerdidos = false;
async function meuAviso() {
  if (!podeAvisar() || Notification.permission !== "granted") return null;
  return (await navigator.serviceWorker.ready).pushManager.getSubscription();
}
const eIOS = /iPad|iPhone|iPod/.test(navigator.userAgent);
const ondeDesbloquear = eIOS ? "Definições do iPhone, Notificações, Vital" : "toque no cadeado ou nos três pontos, Definições do site, Notificações";
// Os telemóveis só deixam pedir autorização dentro de um toque: o pedido vem antes de tudo.
async function ligarAvisos() {
  if (await Notification.requestPermission() !== "granted") throw new Error(`Sem autorização para avisar. Para ligar: ${ondeDesbloquear}.`);
  const d = (await api("/api/definicoes")).push;
  const sw = await navigator.serviceWorker.ready;
  let s = await sw.pushManager.getSubscription();
  if (s && !d.ativos.includes(s.endpoint)) { await s.unsubscribe(); s = null; } // o servidor deixou de a conhecer: faz-se outra
  s = s || await sw.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chaveBytes(d.chave) });
  await api("/api/push", { inscricao: s.toJSON(), manual: true });
  avisosPerdidos = false; nota("Notificações ligadas.");
}
// Ao abrir: se este telemóvel aceitou notificações mas o servidor já não o tem, volta a ligar ou avisa.
async function confirmarAvisos() {
  if (exemplo || !podeAvisar() || Notification.permission !== "granted") return;
  try {
    const d = (await api("/api/definicoes")).push, s = await meuAviso();
    if (s && d.ativos.includes(s.endpoint)) return;
    if (!s) throw new Error("sem inscrição");
    await api("/api/push", { inscricao: s.toJSON() });
  } catch { avisosPerdidos = true; await mostrar(); }
}
function cartaoAvisos() {
  if (!podeAvisar() || Notification.permission === "denied" || !(Notification.permission === "default" || avisosPerdidos)) return "";
  return `<section class="cartao largo-2" style="--i:0"><h2>${avisosPerdidos ? "Os avisos deixaram de chegar" : "Receber os avisos no telemóvel"}</h2><p class="suave">Remédios, refeições e alertas de saúde chegam como notificações do Vital.</p><div class="linha-b"><button type="button" class="b forte largo" data-ligar-avisos>Ativar notificações</button></div></section>`;
}
function blocoAvisos(d, meu) {
  if (!podeAvisar()) return `<p class="suave pequeno">${eIOS ? "Para receber notificações, abra o Vital pelo ícone no ecrã principal (iOS 16.4 ou mais recente)." : "Este navegador não deixa receber notificações. Use o Chrome."}</p>`;
  if (Notification.permission === "denied") return `<p class="suave pequeno">Estão bloqueadas. Para ligar: ${ondeDesbloquear}.</p>`;
  const ligado = meu && d.push.ativos.includes(meu.endpoint);
  return `<p class="suave pequeno">${ligado ? "Ligadas neste telemóvel. Os avisos chegam pela app." : "Desligadas neste telemóvel."}</p><div class="linha-b"><button type="button" class="b" data-ligar-avisos>${ligado ? "Enviar uma de prova" : "Ativar notificações"}</button></div>`;
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-ligar-avisos]"); if (b) ocupar(b, async () => { await ligarAvisos(); await mostrar(); }); });
// ---------- instalar (o Chrome avisa quando dá; o botão usa esse aviso)
let convite = null;
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); convite = e; if (atual === "definicoes" && !folha.open) mostrar(); });
addEventListener("appinstalled", () => { convite = null; nota("Vital instalado."); });
function cartaoInstalar() {
  if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) return "";
  const como = convite ? '<p>Fica com ícone próprio e abre sem barras.</p><div class="linha-b"><button type="button" class="b forte largo" data-instalar>Instalar o Vital</button></div>'
    : eIOS ? "<p>No Safari: botão de partilhar, depois “Adicionar ao ecrã principal”.</p>"
    : "<p>No Chrome: três pontos no canto, depois “Instalar aplicação” ou “Adicionar ao ecrã principal”.</p>";
  return `<section class="cartao" style="--i:0"><h2>Instalar a aplicação</h2>${como}</section>`;
}
document.addEventListener("click", async (e) => { if (!e.target.closest("[data-instalar]") || !convite) return; const c = convite; convite = null; await c.prompt(); await mostrar(); });
async function versao() {
  const v = await api("/api/versao").catch(() => null);
  if (!v) return;
  lingua(v.lingua, (textos) => api("/api/traduzir", { textos }));
  if (v.versao !== VERSAO && !$("#nova")) {
    document.body.insertAdjacentHTML("beforeend", '<div id="nova" role="alert"><span>Há uma versão nova da app.</span><button type="button" class="b forte">Atualizar</button></div>');
    $("#nova button").addEventListener("click", atualizarApp);
  }
}

// Mostra logo que o toque entrou; traz os ficheiros novos e só depois recarrega, para não ficar um ecrã vazio.
async function atualizarApp() {
  if ($("#a-atualizar")) return;
  document.body.insertAdjacentHTML("beforeend", '<div id="a-atualizar" role="status"><i class="roda" aria-hidden="true"></i><p>A atualizar…</p></div>');
  $("#nova")?.remove();
  const trazer = Promise.all(["/", "/app.js", "/graficos.js", "/lingua.js", "/estilo.css"].map((f) => fetch(f, { cache: "reload" }))).catch(() => {});
  await Promise.all([Promise.race([trazer, new Promise((r) => setTimeout(r, 6000))]), new Promise((r) => setTimeout(r, 500))]);
  sessionStorage.atualizado = "1";
  location.reload();
}
if (sessionStorage.atualizado) { delete sessionStorage.atualizado; nota("App atualizada."); }

// ---------- saúde: pergunta do dia, plano e recuperação
const COMOS = [["bem", "Bem"], ["assim", "Mais ou menos"], ["doente", "Estou doente"]];
function cartaoSaude(g) {
  if (!g) return "";
  if (g.fase === "doente") {
    const feitos = g.plano.filter((x) => x.feito).length, agora = hm(new Date().toISOString());
    const depois = g.plano.filter((x) => !x.feito && x.hora >= agora), por = g.plano.filter((x) => !x.feito && x.hora < agora);
    const proximos = depois.length ? depois.slice(0, 3) : por.slice(-3);
    return `<section class="cartao saude doente" style="--i:0"><div class="cab-sec"><h2>A recuperar, ${g.ativa.dia}.º dia</h2><span class="suave pequeno num">${feitos} de ${g.plano.length} feitos</span></div>
      <progress max="${g.plano.length}" value="${feitos}" aria-label="Feitos hoje"></progress>
      ${proximos.length ? `<p class="suave pequeno">${depois.length ? "A seguir" : "Ficou por fazer"}</p><ul class="plano">${proximos.map(passo).join("")}</ul>` : "<p>Por hoje está tudo feito.</p>"}
      <div class="linha-b"><button type="button" class="b forte" data-ir="recuperar">Ver o dia todo</button><button type="button" class="b" data-como="hoje">Como estou</button><button type="button" class="b liso" data-bom>Já estou bom</button></div></section>`;
  }
  if (g.fase === "regresso") return `<section class="cartao saude" style="--i:0"><h2>Regresso, ${g.dia_regresso}.º dia de 4</h2><p>${esc(g.plano[0].texto)}. Se voltar o cansaço fora do comum, recue um dia.</p><div class="linha-b"><button type="button" class="b" data-como="doente">Voltei a piorar</button></div></section>`;
  if (g.respondeu) return "";
  return `<section class="cartao saude" style="--i:0"><h2>Como se sente hoje?</h2><div class="como">${COMOS.map(([k, t]) => `<button type="button" class="b" data-como="${k}">${t}</button>`).join("")}</div></section>`;
}
function ligarSaude(r) {
  $$("[data-feito]", r).forEach((x) => x.addEventListener("change", () => ocupar(null, async () => { await api("/api/gripe/feito", { id: x.dataset.feito, sim: x.checked }); await mostrar(); })));
  $("[data-bom]", r)?.addEventListener("click", (e) => ocupar(e.currentTarget, async () => { await api("/api/doente", { doente: false }); nota("Ainda bem. Volta ao treino aos poucos, em 4 dias."); await mostrar(); }));
}
const ICO_TIPO = { comer: "comida", beber: "gota", medir: "termometro", descansar: "sono", cuidar: "folha", remedio: "remedio" };
const passo = (x) => `<li class="t-${x.tipo}"><label><input type="checkbox" data-feito="${x.id}" ${x.feito ? "checked" : ""}><span class="hora num">${x.hora}</span><span class="o-que"><b>${ICO_TIPO[x.tipo] ? ico(ICO_TIPO[x.tipo], "tipo") : ""}${esc(x.texto)}</b>${x.detalhe ? `<small>${esc(x.detalhe)}</small>` : ""}</span></label></li>`;
async function comoEstou(qual) {
  if (qual === "bem") { await api("/api/checkin", { como: "bem" }); nota("Registado."); return mostrar(); }
  const g = await api("/api/gripe"), doente = g.fase === "doente", novo = !doente, ja = g.hoje;
  if (doente) return comoEstaDoente(g);
  const marcado = (nome, v) => ((ja[nome] || []).includes(v) ? "checked" : "");
  const mosaicos = (nome, o) => `<div class="mosaicos">${Object.entries(o).map(([k, v]) => `<label><input type="checkbox" name="${nome}" value="${k}" ${marcado(nome, k)}><span>${esc(v[0].toUpperCase() + v.slice(1))}</span></label>`).join("")}</div>`;
  const unica = (nome, o, sel) => `<div class="mosaicos">${o.map(([k, v]) => `<label><input type="radio" name="${nome}" value="${k}" ${k === sel ? "checked" : ""}><span>${esc(v)}</span></label>`).join("")}</div>`;
  const iso = (x) => diaISO(new Date(Date.now() - x * 864e5));
  const passos = [
    ["Algum destes agora?", `<p class="suave">São sinais de alarme. Se não tem nenhum, toque em Seguinte.</p>${mosaicos("sintomas", g.urgentes)}<a class="b perigo largo" href="tel:112" id="ligar112" hidden>Ligar 112 agora</a>`],
    ["O que sente?", `${mosaicos("sintomas", g.sintomas)}<label class="campo">Outro<small>Escreva o que não está na lista</small><textarea name="outro" rows="2" maxlength="300">${esc((ja.outro || "").trim())}</textarea></label><fieldset class="escolhas-v"><legend>Quão forte está?</legend>${unica("intensidade", [["leve", "Leve"], ["moderado", "Moderado"], ["forte", "Forte"]], ja.intensidade)}</fieldset>`],
    [doente ? "Como tem andado?" : "Desde quando?", `${doente ? `<fieldset class="escolhas-v"><legend>Comparado com ontem</legend>${unica("como", [["melhor", "Melhor"], ["igual", "Igual"], ["pior", "Pior"]], ja.como)}</fieldset>` : `<label class="campo">Dia em que começou<input name="desde" type="date" min="${iso(59)}" max="${iso(0)}"></label><div class="mosaicos rapidos">${[["Hoje", 0], ["Ontem", 1], ["Há 2 dias", 2], ["Há 3 dias", 3]].map(([t, x]) => `<button type="button" data-dia="${iso(x)}">${t}</button>`).join("")}</div>
      <label class="interruptor"><span>Estou doente<br><small class="suave">Começa o plano de recuperação</small></span><input type="checkbox" name="doente" ${qual === "doente" ? "checked" : ""}></label>`}
      <label class="campo">Febre no termómetro<small>Só se mediu</small><input name="febre" inputmode="decimal" autocomplete="off" placeholder="37,5"></label>`],
    ["Remédios e causas", `<label class="campo">Remédios que está a tomar<small>Nomes separados por vírgulas. As horas marcam-se depois, no plano.</small><input name="medicacao" autocomplete="off" value="${esc(ja.medicacao || "")}"></label>
      <fieldset class="escolhas-v"><legend>Antibiótico?</legend>${unica("antibiotico", Object.entries(g.antibiotico), ja.antibiotico)}</fieldset>
      <fieldset class="escolhas-v"><legend>${novo ? "O que acha que foi?" : "Hoje houve"}</legend>${mosaicos("causas", g.causas)}</fieldset>`],
  ];
  abrir(doente ? "Como está hoje?" : "O que se passa?", `<form class="passos" novalidate><progress max="${passos.length}" value="1" aria-label="Passo"></progress>
    ${passos.map(([t, h], i) => `<section data-passo="${i}" ${i ? "hidden" : ""}><h3>${t}</h3>${h}</section>`).join("")}
    <div class="rodape-fixo"><button type="button" class="b" data-atras hidden>Atrás</button><button type="button" class="b liso" data-ja hidden>Guardar já</button><button class="b forte" data-frente>Seguinte</button></div></form>`);
  folha.classList.add("cheio");
  folha.addEventListener("close", () => folha.classList.remove("cheio"), { once: true });
  const f = $("form", folha), sec = $$("[data-passo]", f);
  let i = 0;
  const ver = (n) => { i = n; sec.forEach((s, k) => (s.hidden = k !== n)); $("progress", f).value = n + 1; $("[data-atras]", f).hidden = !n; $("[data-ja]", f).hidden = !n || n === sec.length - 1; $("[data-frente]", f).textContent = n === sec.length - 1 ? "Guardar" : "Seguinte"; folha.scrollTop = 0; };
  const guardar = () => {
    const d = new FormData(f);
    if (d.get("doente") && !d.get("desde")) { ver(2); nota("Diga o dia em que começou."); return; }
    ocupar($("[data-frente]", f), async () => {
      await api("/api/checkin", { como: d.get("como") || (qual === "doente" ? "pior" : "assim"), sintomas: d.getAll("sintomas"), outro: d.get("outro"), intensidade: d.get("intensidade"),
        causas: d.getAll("causas"), febre: d.get("febre"), desde: d.get("desde"), antibiotico: d.get("antibiotico"), medicacao: d.get("medicacao"), doente: !!d.get("doente") });
      folha.close(); nota("Guardado."); desenhado = ""; await ir(doente || d.get("doente") ? "recuperar" : "hoje");
    });
  };
  f.addEventListener("submit", (e) => { e.preventDefault(); i === sec.length - 1 ? guardar() : ver(i + 1); });
  $("[data-atras]", f).addEventListener("click", () => ver(i - 1));
  $("[data-ja]", f).addEventListener("click", guardar);
  $$("[data-dia]", f).forEach((b) => b.addEventListener("click", () => ($('[name="desde"]', f).value = b.dataset.dia)));
  f.addEventListener("change", () => ($("#ligar112", f).hidden = !$$('[name="sintomas"]:checked', f).some((x) => x.value in g.urgentes)));
  f.dispatchEvent(new Event("change"));
}
function mudarAcordar(hora, depois) {
  abrir("A que horas acordou?", `<form><label class="campo">Hoje<small>Os passos do plano mudam de hora</small><input name="hora" type="time" required value="${hora}"></label><div class="linha-b"><button class="b forte largo">Guardar</button></div></form>`);
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); ocupar($("button", e.target), async () => {
    await api("/api/gripe/acordei", { hora: new FormData(e.target).get("hora") }); folha.close(); await mostrar(); depois?.(); }); });
}
// Já doente: uma folha só, com o que se sabe responder à hora que é. O que houve no dia fica no diário.
function comoEstaDoente(g) {
  const ja = g.hoje, manha = new Date().getHours() < 15 && !g.respondeu;
  const sentia = ja.sintomas ?? g.sentia;
  const nome = (v) => esc(v[0].toUpperCase() + v.slice(1));
  const mosaicos = (campo, o, marcados = []) => `<div class="mosaicos">${o.map(([k, v]) => `<label><input type="checkbox" name="${campo}" value="${k}" ${marcados.includes(k) ? "checked" : ""}><span>${nome(v)}</span></label>`).join("")}</div>`;
  const unica = (campo, o, sel) => `<div class="mosaicos">${o.map(([k, v]) => `<label><input type="radio" name="${campo}" value="${k}" ${k === sel ? "checked" : ""}><span>${esc(v)}</span></label>`).join("")}</div>`;
  const todos = Object.entries(g.sintomas), antes = todos.filter(([k]) => sentia.includes(k)), outros = todos.filter(([k]) => !sentia.includes(k));
  abrir(manha ? "Como acordou?" : "Como está agora?", `<form novalidate>
    <fieldset class="escolhas-v"><legend>Comparado com ontem</legend>${unica("como", [["melhor", "Melhor"], ["igual", "Igual"], ["pior", "Pior"]], ja.como)}</fieldset>
    ${g.alarmes.map((k) => `<fieldset class="escolhas-v alarme"><legend>Marcou ${esc(g.urgentes[k].toLowerCase())} há pouco. Ainda tem?</legend>${unica("alarme_" + k, [["sim", "Sim"], ["nao", "Não"]], (ja.sintomas || []).includes(k) ? "sim" : "")}</fieldset>`).join("")}
    <details class="mais-campos"><summary>${g.alarmes.length ? "Outro sinal de alarme?" : "Algum sinal de alarme?"}</summary>${mosaicos("sintomas", Object.entries(g.urgentes).filter(([k]) => !g.alarmes.includes(k)), sentia)}</details>
    <a class="b perigo largo" href="tel:112" id="ligar112" hidden>Ligar 112 agora</a>
    ${manha ? `<label class="campo">A que horas acordou<small>${g.acordou_por === "pulseira" ? "Pela pulseira. Mude se não estiver certa." : g.acordou_por === "disse" ? "O que disse. Mude se não estiver certa." : "A pulseira ainda não enviou a noite."}</small><input name="acordou" type="time" value="${g.acordou_por === "costume" ? "" : g.acordou}"></label>${g.acordou_por === "costume" ? '<button type="button" class="b largo" data-agora>Acordei agora</button>' : ""}` : ""}
    ${antes.length ? `<fieldset class="escolhas-v"><legend>Ainda sente? Toque para tirar</legend>${mosaicos("sintomas", antes, sentia)}</fieldset>` : ""}
    <details class="mais-campos" ${antes.length ? "" : "open"}><summary>${antes.length ? "Sente mais alguma coisa?" : "O que sente?"}</summary>${mosaicos("sintomas", outros)}
      <label class="campo">Outro<textarea name="outro" rows="2" maxlength="300">${esc((ja.outro ?? g.sentia_outro).trim())}</textarea></label>
      <fieldset class="escolhas-v"><legend>Quão forte está?</legend>${unica("intensidade", [["leve", "Leve"], ["moderado", "Moderado"], ["forte", "Forte"]], ja.intensidade)}</fieldset></details>
    <label class="campo">Já tomou alguma coisa?<input name="medicacao" autocomplete="off" value="${esc(ja.medicacao || "")}" placeholder="Nomes, separados por vírgulas"></label>
    ${g.antibiotico_dito ? "" : `<fieldset class="escolhas-v"><legend>Antibiótico?</legend>${unica("antibiotico", Object.entries(g.antibiotico), ja.antibiotico)}</fieldset>`}
    <label class="campo">Febre<small>Só se mediu</small><input name="febre" inputmode="decimal" autocomplete="off" placeholder="37,5"></label>
    <div class="rodape-fixo"><button class="b forte largo">Guardar</button></div></form>`);
  folha.classList.add("cheio");
  folha.addEventListener("close", () => folha.classList.remove("cheio"), { once: true });
  const f = $("form", folha);
  const comAlarme = () => $("#ligar112", f).hidden = !($$('[name="sintomas"]:checked', f).some((x) => x.value in g.urgentes) || $$('.alarme [value="sim"]:checked', f).length);
  f.addEventListener("change", comAlarme); comAlarme();
  $("[data-agora]", f)?.addEventListener("click", () => ($('[name="acordou"]', f).value = new Date().toTimeString().slice(0, 5)));
  f.addEventListener("submit", (e) => { e.preventDefault(); const d = new FormData(f);
    const porDizer = g.alarmes.find((k) => !d.get("alarme_" + k));
    if (porDizer) { nota(`Diga se ainda tem ${g.urgentes[porDizer].toLowerCase()}.`); $(`[name="alarme_${porDizer}"]`, f).closest("fieldset").scrollIntoView({ block: "center" }); return; }
    ocupar($("button.forte", f), async () => {
    const hora = d.get("acordou");
    // Só se grava a hora que ele pôs ou mudou: a hora habitual nunca passa por cima da pulseira.
    if (hora && hora !== (g.acordou_por === "costume" ? "" : g.acordou)) await api("/api/gripe/acordei", { hora });
    await api("/api/checkin", { como: d.get("como") || "assim", sintomas: [...d.getAll("sintomas"), ...g.alarmes.filter((k) => d.get("alarme_" + k) === "sim")], outro: d.get("outro"), intensidade: d.get("intensidade"),
      febre: d.get("febre"), antibiotico: d.get("antibiotico"), medicacao: d.get("medicacao") });
    folha.close(); nota("Guardado."); desenhado = ""; await ir("recuperar");
  }); });
}
function novoRemedio() {
  const fim = diaISO(new Date(Date.now() + 5 * 864e5));
  abrir("Juntar um remédio", `<form><p class="suave">Escreva o que o médico, o farmacêutico ou o folheto mandam. O Vital só lembra: não escolhe remédios nem doses.</p>
    <label class="campo">Nome<input name="nome" required autocomplete="off"></label><label class="campo">Quanto de cada vez<input name="dose" autocomplete="off" placeholder="1 comprimido"></label>
    <fieldset class="escolhas-v"><legend>A que horas</legend><div class="horas">${["08:00", "", "", ""].map((v, k) => `<input type="time" name="hora" value="${v}" aria-label="Hora ${k + 1}">`).join("")}</div></fieldset>
    <label class="campo">Até quando<input name="ate" type="date" value="${fim}"></label><div class="linha-b"><button class="b forte largo">Guardar</button></div></form>`);
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); const d = new FormData(e.target); ocupar($("button", e.target), async () => {
    await api("/api/remedio", { nome: d.get("nome"), dose: d.get("dose"), ate: d.get("ate"), horas: d.getAll("hora").filter(Boolean) }); folha.close(); nota("Vou lembrar às horas marcadas."); await mostrar(); }); });
}
async function relatorio() {
  const [g, d] = await Promise.all([api("/api/gripe"), api("/api/definicoes")]), p = d.perfil;
  const linhas = [`Relatório de ${data(diaISO(new Date()))}`, g.ativa ? `Doente desde ${data(g.ativa.inicio)} (${g.ativa.dia}.º dia)` : "Sem doença marcada",
    p.alergias ? `Alergias: ${p.alergias}` : "Alergias: não indicadas", p.condicoes ? `Problemas de saúde: ${p.condicoes}` : "",
    g.remedios.length ? "Remédios: " + g.remedios.map((r) => `${r.nome} ${r.dose} às ${r.horas.join(", ")}`).join("; ") : "",
    "", ...g.evolucao.map((x) => [data(x.data), x.como, x.intensidade, x.febre ? `${n(x.febre, 1)} °C` : "", x.sintomas.join(", "), x.outro, x.medicacao, x.antibiotico && x.antibiotico !== "Não" ? `antibiótico: ${x.antibiotico}` : ""].filter(Boolean).join(" · "))].filter((x, k) => x || k === 5).join("\n");
  abrir("Para o médico", `<pre class="relatorio" data-nt>${esc(linhas)}</pre><div class="linha-b"><button type="button" class="b forte largo" data-partilhar>${navigator.share ? "Partilhar" : "Copiar"}</button></div>`);
  $("[data-partilhar]", folha).addEventListener("click", () => ocupar(null, async () => { if (navigator.share) await navigator.share({ text: linhas }).catch(() => {}); else { await navigator.clipboard.writeText(linhas); nota("Copiado."); } }));
}
// O plano do dia por partes; o passo que vem a seguir fica destacado.
function porPartes(plano) {
  const agora = new Date().toTimeString().slice(0, 5), seguinte = plano.find((x) => !x.feito && x.hora >= agora)?.id;
  return [["Manhã", "00:00", "12:00"], ["Tarde", "12:00", "19:00"], ["Noite", "19:00", "24:00"]].map(([nome, de, ate]) => {
    const l = plano.filter((x) => x.hora >= de && x.hora < ate);
    if (!l.length) return "";
    const feitos = l.filter((x) => x.feito).length;
    return `<details class="parte"${feitos === l.length || (ate <= agora && !seguinte) || (ate <= agora) ? "" : " open"}><summary><strong>${nome}</strong><span class="suave pequeno num">${feitos} de ${l.length}</span></summary><ol class="plano dia">${l.map((x) => passo(x).replace('<li class="', `<li class="${x.id === seguinte ? "seguinte " : ""}`)).join("")}</ol></details>`;
  }).join("");
}

const EFEITO = { ajuda: "Ajuda", igual: "Normal", prejudica: "Prejudica" };
async function recuperacao() {
  const r = await api("/api/recuperacao");
  const valorDe = (f) => f.valor == null ? "sem medição" : f.id === "sono" ? horas(f.valor) : comUnidade(f.id, f.valor);
  const normalDe = (f) => f.id === "sono" ? `meta ${horas(f.normal)}` : f.normal == null ? "ainda a aprender o seu normal" : `o seu normal ${comUnidade(f.id, f.normal)}`;
  const linhas = r.fatores.map((f) => `<li><button type="button" class="fator ${f.efeito || ""}" ${f.id === "sono" ? 'data-ir="sono"' : `data-m="${f.id}"`}>
    <span><strong>${esc(f.nome)}</strong><span class="suave pequeno">${esc(normalDe(f))}</span></span>
    <span class="fim"><b class="num">${esc(valorDe(f))}</b><span class="efeito">${EFEITO[f.efeito] || ""}</span></span></button></li>`).join("");
  const tem = r.historico.some((d) => d.valor != null);
  const barras = r.historico.map((d) => {
    const dia = data(d.data, { day: "numeric", month: "short" }), f = d.valor == null ? "" : d.valor >= 67 ? "cima" : d.valor >= 34 ? "meio" : "baixo";
    return `<li aria-label="${dia}: ${d.valor != null ? d.valor + " por cento" : d.doente ? "doente" : "sem valor"}"><b class="num">${d.valor ?? (d.doente ? "D" : "")}</b><i style="height:${d.valor ?? 3}%;--cor:${COR_FAIXA[f] || "var(--linha-forte)"}"></i><span class="num">${+d.data.slice(8)}</span></li>`;
  }).join("");
  return { classe: "medio", html: `<header class="cab"><div><p class="suave pequeno">${r.dia ? `Noite de ${data(r.dia, { weekday: "long", day: "numeric", month: "long" })}` : "Sem noite medida"}</p><h1>Recuperação</h1></div></header>
    <section class="cartao rec-topo" style="--i:0"><div class="mostradores um">${mostradorRec(r)}</div><p>${esc(r.frase)}</p>${r.provisoria ? `<p class="suave pequeno">Provisória: ainda só há ${r.noites} noites sem doença. Fica firme às 7.</p>` : ""}</section>
    ${linhas ? `<section class="cartao" style="--i:1"><h2>O que pesa nesta noite</h2><ul class="lista fatores">${linhas}</ul></section>` : ""}
    <section class="cartao" style="--i:2"><h2>Últimos 14 dias</h2>${tem ? `<ul class="colunas">${barras}</ul>` : '<p class="vazio">Ainda não há dias com percentagem. Os dias de doença não contam.</p>'}</section>
    <section class="cartao" style="--i:3"><h2>Como é feita</h2>
      <p>Compara a noite com o seu próprio normal. Pesa a variabilidade do pulso (metade), o sono (um quarto), o pulso em repouso e um pouco a respiração. Temperatura e oxigénio só descontam.</p>
      <dl class="explica"><dt style="color:var(--bem)">67 a 100</dt><dd>Em cima: bom dia para puxar.</dd><dt style="color:var(--aviso)">34 a 66</dt><dd>A meio: não exagere.</dd><dt style="color:var(--erro)">0 a 33</dt><dd>Em baixo: poupe-se.</dd></dl>
      <p class="suave pequeno">Inspirada na WHOOP, que não publica a sua fórmula: os números não são iguais aos dela. Não é um exame médico.</p></section>` };
}
async function recuperar() {
  const g = await api("/api/gripe"), ev = g.evolucao.slice().reverse(), d = g.dia_plano;
  const doDia = d ? `<section class="cartao saude doente" style="--i:0"><div class="cab-sec"><h2>O seu dia</h2><span class="suave pequeno num">${g.plano.filter((x) => x.feito).length} de ${g.plano.length}</span></div>
      <p class="suave pequeno acordou">${d.acordou_por === "costume" ? `Ainda não sei a que horas acordou: conto das <b class="num">${d.acordou}</b>.` : `Conta a partir das <b class="num">${d.acordou}</b>, quando acordou${d.acordou_por === "pulseira" ? " (pela pulseira)" : ""}.`} <button type="button" class="b liso" data-acordei="${d.acordou_por === "costume" ? "" : d.acordou}">Mudar</button></p>
      ${d.resumo ? `<p>${esc(d.resumo)}</p>` : '<p class="suave pequeno">Plano geral. A equipa pode fazer um só para si, com o que sente e o que come.</p>'}
      <div class="linha-b"><button type="button" class="b ${d.feito_para_si && !d.desatualizado ? "" : "forte"}" data-gerar>${d.feito_para_si ? (d.desatualizado ? "Refazer: os sintomas mudaram" : "Fazer outro plano") : "Fazer o meu plano"}</button><button type="button" class="b" data-como="hoje">Como estou</button></div>
      <progress max="${g.plano.length}" value="${g.plano.filter((x) => x.feito).length}" aria-label="Feitos hoje"></progress>
      ${porPartes(g.plano)}
      ${d.evitar.length ? `<h3>Evite hoje</h3><ul class="simples">${d.evitar.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      <div class="linha-b"><button type="button" class="b liso" data-bom>Já estou bom</button></div></section>`
    : cartaoSaude(g) || '<section class="cartao" style="--i:0"><h2>Hoje já respondeu</h2><div class="linha-b"><button type="button" class="b" data-como="assim">Mudou alguma coisa</button></div></section>';
  return { classe: "medio", html: `<header class="cab"><h1>Doença</h1></header>${doDia}
    <section class="cartao" style="--i:1"><h2>Remédios</h2>${g.remedios.length ? `<ul class="lista">${g.remedios.map((r) => `<li class="topo"><span><strong data-nt>${esc(r.nome)}</strong><br><span class="suave pequeno">${esc([r.dose, r.horas.join(", "), r.ate ? "até " + data(r.ate) : ""].filter(Boolean).join(" · "))}</span></span><button type="button" class="b liso" data-tirar-remedio="${r.id}">Retirar</button></li>`).join("")}</ul>` : '<p class="vazio">Junte o que está a tomar e o Vital lembra às horas, por notificação.</p>'}
      <div class="linha-b"><button type="button" class="b" data-remedio>Juntar remédio</button><button type="button" class="b" data-relatorio>Relatório para o médico</button></div></section>
    <section class="cartao" style="--i:1"><h2>Dia a dia</h2>${ev.length ? `<table><thead><tr><th scope="col">Dia</th><th scope="col">Como estava</th><th scope="col">Febre</th></tr></thead><tbody>${ev.map((x) => `<tr><th scope="row">${data(x.data)}</th><td>${esc(x.como || "–")}${x.sintomas.length || x.outro ? `<br><small class="suave">${esc([...x.sintomas, x.outro].filter(Boolean).join(", "))}</small>` : ""}${x.medicacao || (x.antibiotico && x.antibiotico !== "Não") ? `<br><small class="suave">${esc([x.medicacao, x.antibiotico && x.antibiotico !== "Não" ? "antibiótico: " + x.antibiotico.toLowerCase() : ""].filter(Boolean).join("; "))}</small>` : ""}</td><td class="num">${x.febre ? n(x.febre, 1) + " °C" : "–"}</td></tr>`).join("")}</tbody></table>` : '<p class="vazio">As suas respostas aparecem aqui.</p>'}</section>
    <section class="cartao" style="--i:2"><h2>Vezes que esteve doente</h2>${g.episodios.length ? `<ul class="lista">${g.episodios.map((x) => `<li><div class="topo"><strong>${data(x.inicio)}${x.fim ? " a " + data(x.fim) : ", ainda"}</strong><span class="suave">${x.dias} ${x.dias === 1 ? "dia" : "dias"}</span></div>${x.causas.length ? `<p class="suave pequeno">Antes ou durante: ${esc(x.causas.join(", ").toLowerCase())}</p>` : ""}</li>`).join("")}</ul>` : '<p class="vazio">Ainda não há nenhum registo. Com o tempo vê-se o que costuma vir antes.</p>'}</section>`,
    ligar(r) {
      ligarSaude(r);
      $("[data-acordei]", r)?.addEventListener("click", (e) => mudarAcordar(e.currentTarget.dataset.acordei));
      $("[data-gerar]", r)?.addEventListener("click", (e) => {
        const b = e.currentTarget, gerar = () => ocupar(b, async () => { b.textContent = "A preparar o seu plano…"; await api("/api/plano/gerar", {}); await mostrar(); });
        if (d.acordou_por === "costume") mudarAcordar("", gerar); else gerar();
      });
      $("[data-remedio]", r)?.addEventListener("click", novoRemedio);
      $("[data-relatorio]", r)?.addEventListener("click", () => ocupar(null, relatorio));
      $$("[data-tirar-remedio]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/remedio/apagar", { id: +b.dataset.tirarRemedio }); await mostrar(); })));
    } };
}

// ---------- avisos, registo rápido e o resto
let avisosAgora = [];
const acoesAviso = (a) => `${a.nivel === "urgente" ? '<a class="b" href="tel:112">Ligar 112</a>' : a.nivel === "medico" ? '<a class="b" href="tel:808242424">Ligar SNS 24</a>' : ""}<button type="button" class="b liso" data-visto="${a.id}">Já vi</button>`;
function mostrarAvisos() {
  abrir("Avisos", avisosAgora.length ? avisosAgora.map((a) => `<article class="aviso ${a.nivel}"><p class="tipo">${TIPO[a.nivel]}</p><h2>${esc(a.titulo)}</h2><p>${esc(a.texto)}</p>${a.porque && a.porque !== a.texto ? `<p class="suave pequeno">${esc(a.porque)}</p>` : ""}<div class="linha-b">${acoesAviso(a)}</div></article>`).join("") : '<p class="vazio">Não há avisos. Quando houver, chegam também por notificação.</p>');
  $$("[data-visto]", folha).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/aviso/visto", { id: +b.dataset.visto }); avisosAgora = avisosAgora.filter((a) => a.id !== +b.dataset.visto); await mostrar(); mostrarAvisos(); })));
}
let porEnviar = [], abrirAnexo = false;
function registarRapido() {
  abrir("Registar", `<div class="atalhos"><button type="button" data-q="250">Copo de água<small>250 ml</small></button><button type="button" data-q="500">Garrafa<small>500 ml</small></button><button type="button" data-q="saude">Como me sinto<small>Sintomas e febre</small></button><button type="button" data-q="comida">Refeição<small>Fotografar</small></button><button type="button" data-q="saida">O meu dia<small>Diário de 10 segundos</small></button><button type="button" data-q="ficheiro">Foto ou ficheiro<small>Enviar à equipa</small></button></div>`);
  $$("[data-q]", folha).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => {
    const q = b.dataset.q;
    if (q === "saude") return comoEstou("assim");
    if (q === "saida") return queHouve();
    if (q === "comida") { folha.close(); return fotografar(); }
    folha.close();
    if (q === "ficheiro") { abrirAnexo = true; return ir("falar"); }
    await beber(+q);
  })));
}
// O diário de 10 segundos. «Nada disto» também conta: sem resposta não se sabe se houve.
async function queHouve(dia) {
  const d = await api("/api/diario" + (dia ? `?dia=${dia}` : ""));
  abrir("O meu dia", `<form><div class="segmentos" role="group" aria-label="Que dia">${[[d.ontem, "Ontem"], [d.hoje, "Hoje"]].map(([v, t]) => `<button type="button" data-dia-diario="${v}" aria-pressed="${v === d.dia}">${t}, ${data(v, { day: "numeric", month: "short" })}</button>`).join("")}</div>
    <fieldset class="escolhas-v"><legend>Toque no que houve</legend><div class="mosaicos">${Object.entries(d.opcoes).map(([k, t]) => `<label><input type="checkbox" name="itens" value="${k}" ${d.itens?.includes(k) ? "checked" : ""}><span>${esc(t)}</span></label>`).join("")}</div></fieldset>
    <p class="suave pequeno">Se não houve nada, guarde sem marcar: esses dias também contam.</p><div class="linha-b"><button class="b forte largo">Guardar</button></div></form>`);
  $$("[data-dia-diario]", folha).forEach((b) => b.addEventListener("click", () => ocupar(b, () => queHouve(b.dataset.diaDiario))));
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); const f = new FormData(e.target); ocupar($("button.forte", e.target), async () => {
    await api("/api/diario", { dia: d.dia, itens: f.getAll("itens") }); folha.close(); nota("Guardado."); await mostrar(); }); });
}
const emHoras = (l) => l.unidade === "min";
const valorSemana = (l, v) => v == null ? "–" : emHoras(l) ? horas(v) : `${n(v, l.casas)}${l.unidade ? " " + l.unidade : ""}`;
function diferenca(l) {
  if (l.agora == null || l.antes == null) return "Ainda sem semana anterior para comparar";
  const d = +(l.agora - l.antes).toFixed(l.casas);
  if (!d) return "Igual à semana anterior";
  return `${d > 0 ? "Mais" : "Menos"} ${emHoras(l) ? horas(Math.abs(d)) : n(Math.abs(d), l.casas) + (l.unidade ? " " + l.unidade : "")} que na semana anterior (${valorSemana(l, l.antes)})`;
}
async function semana() {
  const d = await api("/api/semana");
  return { classe: "estreito", html: `<header class="cab"><h1>A minha semana</h1></header>
    ${d.texto ? `<section class="cartao" style="--i:0"><div class="cab-sec"><h2>O que a equipa diz</h2><span class="suave pequeno num">${data(d.texto.quando.slice(0, 10))}</span></div><p class="texto">${esc(d.texto.texto)}</p></section>` : ""}
    <section class="cartao" style="--i:1"><ul class="lista">${d.linhas.map((l) => `<li><div class="topo"><span>${l.nome}</span><b class="num">${valorSemana(l, l.agora)}</b></div>
      <p class="suave pequeno">${l.agora == null ? "Sem valores nos últimos 7 dias" : diferenca(l)}${l.dias && l.dias < 7 ? `. Média de ${l.dias} ${l.dias === 1 ? "dia" : "dias"}` : ""}</p></li>`).join("")}</ul></section>
    <p class="suave pequeno">Últimos 7 dias. Passos, água e refeições contam até ontem. Com poucos dias, é cedo para tirar conclusões.</p>` };
}
function editarMemoria(x) {
  abrir(x ? "Corrigir" : "A equipa deve saber", `<form><label class="campo">Em poucas palavras<textarea name="texto" rows="3" required maxlength="200">${esc(x?.texto || "")}</textarea></label><div class="linha-b"><button class="b forte largo">Guardar</button></div></form>`);
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); ocupar($("button.forte", e.target), async () => {
    await api("/api/memoria", { id: x?.id, texto: new FormData(e.target).get("texto") }); folha.close(); nota("Guardado."); await mostrar(); }); });
}
async function saber() {
  const d = await api("/api/memoria");
  const PERFIL = { nascimento: "Nascimento", altura: "Altura", peso: "Peso", objetivos: "Objetivos", alergias: "Alergias", condicoes: "Problemas de saúde", medicacao: "Medicação", comidas: "Comida", acordar: "Acorda às" };
  return { classe: "estreito", html: `<header class="cab"><h1>O que a equipa sabe</h1></header>
    <section class="cartao" style="--i:0"><h2>Aprendido nas conversas</h2>
      ${d.itens.length ? `<ul class="lista">${d.itens.map((x) => `<li><p data-nt>${esc(x.texto)}</p><div class="linha-b"><span class="suave pequeno">${x.origem === "eu" ? "escrito por si" : "de uma conversa"}, ${data(x.quando.slice(0, 10))}</span><button type="button" class="b liso" data-corrigir="${x.id}">Corrigir</button><button type="button" class="b liso" data-esquecer="${x.id}">Apagar</button></div></li>`).join("")}</ul>` : '<p class="vazio">Ainda nada. Vai aparecendo à medida que conversa.</p>'}
      <label class="interruptor"><span>Aprender com as conversas</span><input type="checkbox" data-aprender ${d.ligada ? "checked" : ""}></label>
      <div class="linha-b"><button type="button" class="b forte" data-novo>Acrescentar</button>${d.itens.length ? '<button type="button" class="b liso" data-esquecer-tudo>Apagar tudo</button>' : ""}</div></section>
    <section class="cartao" style="--i:1"><h2>O seu perfil</h2>${Object.keys(d.perfil).length ? `<dl class="explica">${Object.entries(d.perfil).filter(([k]) => PERFIL[k]).map(([k, v]) => `<dt>${PERFIL[k]}</dt><dd data-nt>${esc(v)}</dd>`).join("")}</dl>` : '<p class="vazio">Por preencher.</p>'}
      <div class="linha-b"><button type="button" class="b" data-ir="definicoes">Mudar nas definições</button></div></section>
    `,
    ligar(r) {
      $("[data-novo]", r).addEventListener("click", () => editarMemoria());
      $("[data-aprender]", r).addEventListener("change", (e) => ocupar(null, async () => { await api("/api/prefs", { memoria: e.target.checked }); nota("Guardado."); }));
      $$("[data-corrigir]", r).forEach((b) => b.addEventListener("click", () => editarMemoria(d.itens.find((x) => x.id === +b.dataset.corrigir))));
      $$("[data-esquecer]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/memoria/apagar", { id: +b.dataset.esquecer }); nota("Apagado."); await mostrar(); })));
      $("[data-esquecer-tudo]", r)?.addEventListener("click", (e) => { if (confirm("Apagar tudo o que a equipa aprendeu?")) ocupar(e.currentTarget, async () => { await api("/api/memoria/apagar", { tudo: true }); await mostrar(); }); });
    } };
}
const marca = (bom) => `<i class="ponto" style="--cor:${bom == null ? "var(--texto2)" : bom ? "var(--bem)" : "var(--aviso)"}"></i>`;
async function padroes() {
  const d = await api("/api/padroes"), e = d.experiencia;
  return { classe: "estreito", html: `<header class="cab"><h1>O que me faz bem e mal</h1></header>
    <section class="cartao" style="--i:0"><h2>O que se repete</h2>
      ${d.padroes.length ? `<ul class="lista">${d.padroes.map((p) => `<li><p>${marca(p.bom)}${esc(p.frase)}</p><p class="suave pequeno">${p.com} noites contra ${p.sem}</p></li>`).join("")}</ul>` : `<p class="suave">Ainda nada. São precisos ${d.minimo} dias com e ${d.minimo} sem cada coisa. Já marcou ${d.dias} ${d.dias === 1 ? "dia" : "dias"}.</p>`}
      ${d.a_juntar.length ? `<p class="suave pequeno">A juntar: ${d.a_juntar.map((x) => `${esc(x.nome.toLowerCase())} (${x.com} com, ${x.sem} sem)`).join("; ")}.</p>` : ""}
      <div class="linha-b"><button type="button" class="b forte" data-diario>Marcar o meu dia</button></div>
      <p class="suave pequeno">São coincidências que se repetem, não provas de causa. Os dias de doença ficam de fora.</p></section>
    <section class="cartao" style="--i:1"><h2>Experiência de 2 semanas</h2>
      ${e ? `<p><strong>${esc(e.nome)}</strong></p><progress max="${e.dias}" value="${e.acabou ? e.dias : e.dia - 1}" aria-label="Dias passados"></progress>
        <p class="suave pequeno">${e.acabou ? "Terminou." : `Dia ${e.dia} de ${e.dias}.`} Cumpriu ${e.cumpridos} de ${e.sabidos} dias com resposta.</p>
        ${e.resultado.length ? `<ul class="lista">${e.resultado.map((x) => `<li><p>${marca(x.bom)}${esc(x.frase)}</p></li>`).join("")}</ul>` : '<p class="suave pequeno">O antes e depois aparece com pelo menos 5 noites de cada lado.</p>'}
        <div class="linha-b"><button type="button" class="b ${e.acabou ? "forte" : "liso"}" data-fim>${e.acabou ? "Guardar e fechar" : "Desistir"}</button></div>`
      : `<p class="suave">Escolha uma. Verifica-se sozinha pelo diário e pela pulseira.</p><div class="atalhos">${Object.entries(d.opcoes).map(([k, t]) => `<button type="button" data-comecar="${k}">${esc(t)}</button>`).join("")}</div>`}</section>
    ${d.antigas.length ? `<section class="cartao" style="--i:2"><h2>As anteriores</h2><ul class="lista">${d.antigas.map((x) => `<li><div class="topo"><strong>${esc(x.nome)}</strong><span class="suave">${data(x.inicio)}</span></div><p class="suave pequeno">${x.cumpridos} de ${x.sabidos} dias. ${esc(x.resultado.map((y) => y.frase).join(" "))}</p></li>`).join("")}</ul></section>` : ""}`,
    ligar(r) {
      $("[data-diario]", r).addEventListener("click", () => ocupar(null, () => queHouve()));
      $$("[data-comecar]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/experiencia", { chave: b.dataset.comecar }); nota("Experiência começada."); await mostrar(); })));
      $("[data-fim]", r)?.addEventListener("click", (ev) => ocupar(ev.currentTarget, async () => { await api("/api/experiencia/terminar", {}); await mostrar(); }));
    } };
}
async function mais() {
  const itens = [["recuperacao", "coracao", "Recuperação", "Como acordou o corpo"], ["padroes", "sono", "Bem e mal", "O que se repete"], ["memoria", "falar", "O que a equipa sabe", "Ver e apagar"], ["semana", "hoje", "A minha semana", "Comparada com a anterior"], ["sono", "sono", "Sono", "Noites e fases"], ["recuperar", "cura", "Doença", "Gripe, plano e histórico"], ["dados", "dados", "Dados", "Gráficos e tabelas"], ["treino", "treino", "Treino", "Esforço e planos"], ["comida", "comida", "Comida", "Refeições e calorias"], ["definicoes", "roda", "Definições", "Equipa, pulseira e aspeto"]];
  const extra = [["conversas", "historico", "Conversas", "O que já perguntou"], ["estou", "coracao", "Como estou", "Sintomas e febre"]];
  return { classe: "estreito", html: `<header class="cab"><h1>Mais</h1></header><div class="grelha">${itens.map(([k, i, t, d], j) => `<button type="button" class="cartao mosaico" style="--i:${j}" data-ir="${k}">${ico(i)}<strong>${t}</strong><span class="suave pequeno">${d}</span></button>`).join("")}${extra.map(([k, i, t, d], j) => `<button type="button" class="cartao mosaico" style="--i:${itens.length + j}" data-atalho="${k}">${ico(i)}<strong>${t}</strong><span class="suave pequeno">${d}</span></button>`).join("")}</div>`,
    ligar(r) {
      $('[data-atalho="conversas"]', r).addEventListener("click", () => ocupar(null, async () => { await ir("falar"); await historico(); }));
      $('[data-atalho="estou"]', r).addEventListener("click", () => ocupar(null, () => comoEstou("assim")));
    } };
}

// ---------- pulso ao segundo, direto da pulseira por Bluetooth
const botaoVivo = () => navigator.bluetooth ? '<div class="linha-b"><button type="button" class="b forte" data-aovivo>Ver o pulso ao segundo</button></div>' : "";
async function pulsoAoVivo() {
  const ap = await navigator.bluetooth.requestDevice({ filters: [{ services: ["heart_rate"] }] });
  abrir("Pulso ao vivo", `<p class="enorme num" style="color:var(--c-pulso)"><span id="bpm">–</span> <span class="suave pequeno">bpm</span></p><p class="suave" id="bpm-estado" role="status">A ligar à pulseira…</p><div id="g-vivo"></div>`);
  folha.addEventListener("close", () => ap.gatt.disconnect(), { once: true });
  const servidor = await ap.gatt.connect(), c = await (await servidor.getPrimaryService("heart_rate")).getCharacteristic("heart_rate_measurement"), pts = [];
  c.addEventListener("characteristicvaluechanged", (e) => {
    const v = e.target.value, bpm = v.getUint8(0) & 1 ? v.getUint16(1, true) : v.getUint8(1), alvo = $("#bpm", folha);
    if (!alvo || !bpm) return;
    alvo.textContent = bpm; $("#bpm-estado", folha).textContent = "Ao vivo, direto da pulseira.";
    pts.push([new Date().toISOString(), bpm]); if (pts.length > 180) pts.shift();
    grafico($("#g-vivo", folha), { pts, cor: "var(--c-pulso)", nome: "Pulso ao vivo", fmt: (x) => `${n(x)} bpm`, rotulo: (x) => hm(x) });
  });
  await c.startNotifications();
}

// ---------- ecrã: sono
let noiteEscolhida = "";
// "Noite de 25 para 26 de dezembro": o dia em que acordou sozinho confunde.
function nomeNoite(iso) {
  const d = new Date(iso + "T12:00"), a = new Date(d - 864e5);
  return `Noite de ${a.getMonth() === d.getMonth() ? a.getDate() : data(local(a).slice(0, 10), { day: "numeric", month: "long" })} para ${data(iso, { day: "numeric", month: "long" })}`;
}
async function sono() {
  const d = await api(`/api/noite${noiteEscolhida ? "?d=" + noiteEscolhida : ""}`), x = d.noite;
  if (!x) return { classe: "estreito", html: '<header class="cab"><h1>Sono</h1></header><p class="vazio">Ainda não há nenhuma noite. Durma com a pulseira e abra a app da Google de manhã para sincronizar.</p>' };
  const total = x.profundo + x.rem + x.leve || 0, pc = (v) => total && v != null ? Math.round(v / total * 100) : null;
  const barra = (nome, v, cor, tipico, p = pc(v)) => `<li style="--cor:${cor}"><div class="topo"><span><i class="ponto"></i>${nome}</span><span class="num"><b>${horas(v)}</b>${p != null ? ` · ${p}%` : ""}</span></div>
    <div class="trilha">${tipico ? `<span class="tipico" style="left:${tipico[0]}%;width:${tipico[1] - tipico[0]}%"></span>` : ""}<i style="width:${p ?? 0}%"></i></div>${tipico ? `<small class="suave">habitual em adultos: ${tipico[0]} a ${tipico[1]}%</small>` : ""}</li>`;
  const factos = [["Deitou-se", hm(x.inicio)], ["Acordou", hm(x.fim)], ["Na cama", horas(x.na_cama)], ["Eficiência", x.eficiencia != null ? x.eficiencia + "%" : "–"],
    ["Vezes que acordou", n(x.despertares)], ["Até ao sono profundo", x.ate_profundo != null ? `${x.ate_profundo} min` : "–"], ["Pulso médio", x.pulso_medio ? `${x.pulso_medio} bpm` : "–"], ["Pulso mínimo", x.pulso_min ? `${x.pulso_min} bpm` : "–"], ...(x.sestas ? [["Sestas", horas(x.sestas)]] : [])];
  const antigas = d.noites.slice(0, 14).reverse(), maxT = Math.max(480, ...antigas.map((a) => a.total || 0));
  return { classe: "medio", html: `
    <header class="cab"><h1>Sono</h1></header>
    <div class="fichas" role="group" aria-label="Escolher a noite">${d.noites.slice(0, 30).map((a) => `<button type="button" data-noite="${a.data}" aria-pressed="${a.data === x.data}"><small>${data(a.data, { weekday: "short" })}</small><b>${data(a.data)}</b></button>`).join("")}</div>
    <section class="cartao" style="--i:0"><p class="suave">${nomeNoite(x.data)}</p>
      <p class="enorme num">${conta("sono", x.total)}</p>
      <p class="leitura" id="fase-lida" aria-live="polite">Toque num bloco para ver a hora e a duração.</p>
      <div class="hipno-caixa"><ul class="eixo-fases" aria-hidden="true">${FASES.map((f) => `<li>${f[1].split(" ")[0]}</li>`).join("")}</ul><div class="hipno-area">${x.fases.length ? hipnograma(x) : '<p class="vazio">Sem fases medidas.</p>'}<div class="horas-eixo num"><span>${hm(x.inicio)}</span><span>${hm((+new Date(x.inicio) + +new Date(x.fim)) / 2)}</span><span>${hm(x.fim)}</span></div></div></div></section>
    <section class="cartao" style="--i:1"><h2>Fases</h2><ul class="barras">${barra("Profundo", x.profundo, "var(--f-fundo)", [13, 23])}${barra("Sonhos", x.rem, "var(--f-rem)", [20, 25])}${barra("Leve", x.leve, "var(--f-leve)", [45, 60])}${barra("Acordado", x.acordado, "var(--f-acordado)", null, x.na_cama ? Math.round((x.acordado || 0) / x.na_cama * 100) : null)}</ul>
      <dl class="explica"><dt>Profundo</dt><dd>O corpo recupera e reforça as defesas.</dd><dt>Sonhos</dt><dd>O cérebro arruma o dia, a memória e as emoções.</dd><dt>Leve</dt><dd>A maior parte da noite, entre as outras duas.</dd></dl>
      <p class="suave pequeno">As fases são uma aproximação da pulseira. O que conta é a tendência, não uma noite.</p></section>
    ${x.vfc?.length > 2 ? `<section class="cartao" style="--i:2"><h2>Variabilidade do pulso ao longo da noite</h2><div id="g-vfc"></div><p class="suave pequeno">Mais alto costuma indicar um corpo descansado. Sobe e desce muito: conta o conjunto.</p></section>` : ""}
    ${x.spo2?.length > 2 ? `<section class="cartao" style="--i:2"><h2>Oxigénio ao longo da noite</h2><div id="g-spo2"></div><p class="suave pequeno">Um valor baixo isolado costuma ser má leitura no pulso.</p></section>` : ""}
    ${Object.keys(x.respiracao_fases || {}).length ? `<section class="cartao" style="--i:2"><h2>Respiração por fase</h2><dl class="factos">${[["fundo", "Profundo"], ["leve", "Leve"], ["sonhos", "Sonhos"]].filter(([k]) => x.respiracao_fases[k]).map(([k, t]) => `<div><dt>${t}</dt><dd class="num">${n(x.respiracao_fases[k], 1)} por min</dd></div>`).join("")}</dl></section>` : ""}
    <section class="cartao" style="--i:2"><h2>Números da noite</h2><dl class="factos">${factos.map(([a, b]) => `<div><dt>${a}</dt><dd class="num">${b}</dd></div>`).join("")}</dl></section>
    <section class="cartao" style="--i:3"><h2 class="com-ico" style="--cor:var(--c-pulso)">${ico("coracao", "bate")}Pulso durante a noite</h2>${x.pulso.length ? '<div id="g-noite"></div>' : '<p class="vazio">Não há pulso guardado para esta noite.</p>'}</section>
    <div class="grelha">${x.sinais.map((k, i) => { const [txt, cls] = posicao(k); return `<button type="button" class="cartao sinal ${cls}" style="--i:${i + 4};--cor:${M[k.id].cor}" data-m="${k.id}"><span class="rot">${esc(M[k.id].curto || k.nome)}</span><span class="grande num">${conta(k.id, k.valor)} <small>${k.valor == null ? "" : esc(k.unidade)}</small></span><span class="quando">${txt}</span></button>`; }).join("")}</div>
    <section class="cartao" style="--i:9"><div class="cab-sec"><h2>Noite a noite</h2><button type="button" class="b liso" data-m="sono">Ver evolução</button></div>
      <div class="colunas-noites">${antigas.map((a, i) => `<button type="button" data-noite="${a.data}" aria-pressed="${a.data === x.data}" aria-label="${data(a.data)}: ${horas(a.total)}"><span class="num">${horas(a.total)}</span><span class="pilha" style="height:${(a.total || 0) / maxT * 140}px;--i:${i}">${[["profundo", "--f-fundo"], ["leve", "--f-leve"], ["rem", "--f-rem"]].map(([k, v]) => `<i style="flex:${a[k] || 0};background:var(${v})"></i>`).join("")}</span><small>${data(a.data, { day: "numeric", month: "numeric" })}</small></button>`).join("")}</div>
      <details><summary>Todas as noites em tabela</summary><div class="rola"><table><thead><tr>${["Noite", "Dormiu", "Deitou", "Acordou", "Profundo", "Sonhos", "Leve", "Acordado", "Eficiência"].map((t) => `<th scope="col">${t}</th>`).join("")}</tr></thead><tbody>${d.noites.map((a) => `<tr><th scope="row">${data(a.data)}</th><td>${horas(a.total)}</td><td>${hm(a.inicio)}</td><td>${hm(a.fim)}</td><td>${horas(a.profundo)}</td><td>${horas(a.rem)}</td><td>${horas(a.leve)}</td><td>${horas(a.acordado)}</td><td>${a.eficiencia != null ? a.eficiencia + "%" : "–"}</td></tr>`).join("")}</tbody></table></div></details></section>`,
    ligar(r) {
      if (x.pulso.length) graficoPulso($("#g-noite", r), x.pulso);
      for (const [id, pts, cor, un, nome] of [["#g-vfc", x.vfc, "var(--c-vari)", "ms", "Variabilidade durante a noite"], ["#g-spo2", x.spo2, "var(--c-oxi)", "%", "Oxigénio durante a noite"]]) {
        if ($(id, r)) grafico($(id, r), { pts, cor, nome, fmt: (v) => `${n(v)} ${un}`, rotulo: (h) => hm(h) });
      }
      $$("[data-noite]", r).forEach((b) => b.addEventListener("click", () => { noiteEscolhida = b.dataset.noite; mostrar(); }));
      const ler = (e) => { const b = e.target.closest(".bloco"); if (b) $("#fase-lida", r).innerHTML = `<b style="color:${b.getAttribute("fill")}">${b.dataset.fase}</b> às ${b.dataset.hora}, durante ${b.dataset.min} min`; };
      $(".hipno-area", r).addEventListener("pointerdown", ler); $(".hipno-area", r).addEventListener("pointerover", ler);
      const col = $(".colunas-noites", r); col.scrollLeft = col.scrollWidth;
      const f = $(".fichas [aria-pressed=true]", r); if (f) f.parentElement.scrollLeft = f.offsetLeft - f.parentElement.clientWidth / 2;
    } };
}

// ---------- ecrã: dados
let quantosDados = 30, metrica = "passos";
const COLUNAS = ["sono", "pulso_repouso", "variabilidade", "respiracao", "temperatura", "oxigenio", "passos", "km", "kcal", "esforco", "peso"];
async function dados() {
  const t = await api(`/api/tabela?dias=${quantosDados}`), ds = dias(t.inicio, t.fim), porDia = Object.fromEntries(t.linhas.map((l) => [l.data, l]));
  const vals = ds.map((d) => porDia[d]?.[metrica] ?? null), tem = vals.filter((v) => v != null), nn = t.normais[metrica];
  return { classe: "medio", html: `
    <header class="cab"><h1>Dados</h1></header>
    <div class="segmentos" role="group" aria-label="Período">${[7, 30, 90, 180].map((d) => `<button type="button" aria-pressed="${d === quantosDados}" data-dias="${d}">${d} dias</button>`).join("")}</div>
    <div class="fichas" role="group" aria-label="Escolher o valor">${COLUNAS.map((m) => `<button type="button" data-metrica="${m}" aria-pressed="${m === metrica}" style="--cor:${M[m].cor}"><b>${M[m].curto || M[m].nome}</b></button>`).join("")}</div>
    <section class="cartao" style="--i:0"><div class="cab-sec"><h2>${M[metrica].nome}</h2><span class="suave pequeno">${tem.length} ${tem.length === 1 ? "dia com valor" : "dias com valor"}</span></div>
      <div id="g-dados"></div>${estatisticas(metrica, tem)}<p class="suave pequeno">${EXPLICA[metrica]}</p></section>
    <section class="cartao" style="--i:1"><div class="cab-sec"><h2>Tudo, dia a dia</h2><button type="button" class="b liso" data-csv>Descarregar CSV</button></div>
      <div class="rola"><table class="densa"><thead><tr><th scope="col">Dia</th>${COLUNAS.map((m) => `<th scope="col"><button type="button" data-metrica="${m}" aria-pressed="${m === metrica}">${M[m].curto || M[m].nome}</button></th>`).join("")}</tr></thead>
      <tbody>${t.linhas.map((l) => `<tr><th scope="row">${data(l.data)}</th>${COLUNAS.map((m) => `<td class="${m === metrica ? "sel" : ""}">${l[m] == null ? '<span class="nada">–</span>' : soValor(m, l[m])}</td>`).join("")}</tr>`).join("")}</tbody></table></div></section>`,
    ligar(r) {
      grafico($("#g-dados", r), { pts: ds.map((d, i) => [d, vals[i]]), cor: M[metrica].cor, barras: barrasDe(metrica), faixa: nn?.pronto ? nn : null, marcados: new Set(t.doente), nome: M[metrica].nome,
        fmt: (v) => comUnidade(metrica, v), rotulo: (d, curto) => data(d, curto ? undefined : { weekday: "long", day: "numeric", month: "long" }), eixo: eixoDe(metrica) });
      $$("[data-dias]", r).forEach((b) => b.addEventListener("click", () => { quantosDados = +b.dataset.dias; mostrar(); }));
      $$("[data-metrica]", r).forEach((b) => b.addEventListener("click", () => { metrica = b.dataset.metrica; mostrar(); }));
      const f = $(".fichas [aria-pressed=true]", r); f.parentElement.scrollLeft = f.offsetLeft - f.parentElement.clientWidth / 2;
      $("[data-csv]", r).addEventListener("click", () => {
        const csv = [["data", ...COLUNAS].join(";"), ...t.linhas.map((l) => [l.data, ...COLUNAS.map((m) => l[m] == null ? "" : String(l[m]).replace(".", ","))].join(";"))].join("\r\n");
        const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv" })); a.download = `vital-${t.fim}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      });
    } };
}

// ---------- ligar a pulseira
async function ligarPulseira() {
  const l = await api("/api/ligacao");
  const cop = (t) => `<div class="copiar"><code>${esc(t)}</code><button type="button" class="b" data-copiar="${esc(t)}">Copiar</button></div>`;
  const lnk = (u, t) => `<a href="${u}" target="_blank" rel="noopener">${t}</a>`;
  abrir("Ligar a pulseira", `${l.cliente ? `<p>O acesso já está guardado. Entre com a conta Google que usa na pulseira.</p><div class="linha-b"><button type="button" class="b forte largo" data-entrar>Entrar com a Google</button></div><details><summary>Trocar o ID e o segredo</summary>` : `<p>A Google só entrega os dados a uma aplicação registada por si. É mais fácil no computador.</p>`}
  <ol class="passos">
    <li>Use a conta Google que tem na pulseira e crie um projeto chamado Vital em ${lnk("https://console.cloud.google.com/projectcreate", "Google Cloud")}.</li>
    <li>${lnk("https://console.cloud.google.com/apis/library/health.googleapis.com", "Ative a Google Health API")} nesse projeto.</li>
    <li>Em ${lnk("https://console.cloud.google.com/auth/overview", "Plataforma de autenticação")}, carregue em começar. Nome: Vital. Público: Externo.</li>
    <li>Em ${lnk("https://console.cloud.google.com/auth/audience", "Público")}, carregue em «Publicar app». Sem isto a ligação cai de 7 em 7 dias.</li>
    <li>Em ${lnk("https://console.cloud.google.com/auth/clients", "Clientes")}, crie um do tipo «Aplicação Web» e ponha este endereço de redirecionamento: ${cop(l.volta)}</li>
    <li>Cole aqui o que a Google mostrar no fim.</li></ol>
  <form><label class="campo">ID do cliente<input name="id" autocomplete="off" autocapitalize="off" spellcheck="false" required placeholder="….apps.googleusercontent.com"></label>
    <label class="campo">Segredo do cliente<input name="segredo" type="password" autocomplete="off" required></label>
    <div class="linha-b"><button class="b forte largo">Guardar e entrar com a Google</button></div></form>
  <p class="suave pequeno" style="margin-top:14px">A Google vai avisar que a aplicação não foi verificada. É normal: é a sua. Escolha Avançadas e continue. O Vital só pede para ler.</p>${l.cliente ? "</details>" : ""}`);
  const vai = (corpo) => async () => { location.href = (await api("/api/ligar", corpo)).ir; };
  $("[data-entrar]", folha)?.addEventListener("click", (e) => ocupar(e.currentTarget, vai({})));
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); ocupar($("button.forte", e.target), vai(Object.fromEntries(new FormData(e.target)))); });
  $("[data-copiar]", folha).addEventListener("click", async (e) => { await navigator.clipboard.writeText(e.currentTarget.dataset.copiar); nota("Copiado."); });
}

// ---------- ecrã: definições
const TEMAS = [["aurora", "Aurora"], ["neon", "Néon"], ["claro", "Claro"]];
function tema(t) {
  document.documentElement.dataset.tema = t; localStorage.tema = t;
  $('meta[name="theme-color"]').content = getComputedStyle(document.documentElement).getPropertyValue("--fundo").trim();
}
const SECCOES = [["equipa", "Equipa"], ["pulseira", "Pulseira"], ["eu", "Sobre mim"], ["app", "Aplicação"]];
let seccao = "equipa";
const NOMES_SKILL = { alimentacao: "Alimentação", doenca: "Doença" };
const nomeSkill = (s) => NOMES_SKILL[s] || (s[0].toUpperCase() + s.slice(1)).replaceAll("-", " ");

async function definicoes() {
  const meu = await meuAviso().catch(() => null);
  const [d, eq] = await Promise.all([api("/api/definicoes"), api("/api/equipa")]);
  const p = d.perfil, l = d.ligacao, falhas = Object.keys(d.sync_erros || {});
  const c = (k, t, extra = "") => `<label class="campo">${t}<input name="${k}" value="${esc(p[k] ?? "")}" autocomplete="off" ${extra}></label>`;
  const marca = (x) => x.original ? (x.alterado ? '<em class="marca">alterado</em>' : "") : '<em class="marca">seu</em>';
  const corpo = {
    equipa: () => `<p class="suave">Quem lhe responde. Toque para ver o que cada um sabe, mudar as instruções ou criar outro.</p>
      <div class="grelha">${eq.agentes.map((a, i) => `<button type="button" class="cartao agente" style="--i:${i}" data-agente="${a.id}"><span class="avatar" aria-hidden="true" style="--h:${(i * 67 + 250) % 360}">${esc(a.nome[0])}</span><strong>${esc(a.nome)}</strong><span class="suave pequeno">${esc(a.papel)}</span><span class="etiquetas">${a.skills.map((s) => `<i>${esc(nomeSkill(s))}</i>`).join("")}</span>${marca(a)}</button>`).join("")}</div>
      <div class="linha-b"><button type="button" class="b forte" data-agente="">Novo agente</button></div>
      <h2 class="titulo-sec">Skills</h2><p class="suave pequeno">O que os agentes sabem fazer. Uma skill pode servir vários.</p>
      <section class="cartao" style="--i:5"><ul class="lista">${eq.skills.map((s) => `<li><button type="button" class="linha-skill" data-skill="${s.id}"><span><strong>${esc(nomeSkill(s.id))}</strong> ${marca(s)}<br><span class="suave pequeno">${s.fixa ? "Regras de segurança, para todos" : esc(s.usada_por.join(", ") || "Ninguém a usa ainda")}</span></span><span aria-hidden="true">›</span></button></li>`).join("")}</ul></section>
      <div class="linha-b"><button type="button" class="b" data-skill="">Nova skill</button></div>`,
    pulseira: () => `<section class="cartao" style="--i:0"><h2>${esc(d.aparelho?.nome || (l.ligado ? "Pulseira ligada" : "Pulseira por ligar"))}</h2>
      <dl class="factos">${[["Bateria", d.aparelho?.bateria != null ? d.aparelho.bateria + "%" : "–"], ["Pulseira enviou", ha(d.aparelho?.sincronizado)], ["Vital foi buscar", ha(d.sync)], ["Ligação", l.ligado ? "Ativa" : "Parada"]].map(([a, b]) => `<div><dt>${a}</dt><dd class="num">${b}</dd></div>`).join("")}</dl>
      <p class="suave pequeno">Os valores só chegam aqui depois de a pulseira sincronizar com a app Google Health: abra-a para os ter mais cedo. As atualizações da pulseira também só aparecem lá, porque a Google não as diz a outras apps.</p>
      <p class="suave pequeno">Para o pulso ao segundo: na Google Health ligue “Share heart rate” na Fitbit Air. O botão aparece no Hoje, em navegadores com Bluetooth (Chrome no Android e no computador).</p>
      ${falhas.length ? `<p class="suave pequeno" style="margin-top:10px">Falharam na última volta: ${esc(falhas.join(", "))}.</p>` : ""}
      <p class="suave pequeno" style="margin-top:10px">O Vital vai à Google de 2 em 2 minutos e sempre que abre a app. A pulseira só envia através da app Google Health no telemóvel: deixe-a aberta em segundo plano, com o Bluetooth ligado.</p>
      <div class="linha-b"><button type="button" class="b" data-l>${l.ligado ? "Voltar a ligar" : "Ligar a pulseira"}</button>${l.ligado ? '<button type="button" class="b forte" data-s>Atualizar agora</button>' : ""}</div></section>`,
    eu: () => `<form class="cartao" style="--i:0"><h2>Sobre si</h2><p class="suave pequeno">Serve para a equipa acertar nos conselhos. Pode deixar em branco.</p>
      ${c("nascimento", "Data de nascimento", 'type="date"')}${c("peso", "Peso em kg", 'inputmode="decimal"')}${c("altura", "Altura em cm", 'inputmode="numeric"')}
      ${c("objetivos", "O que quer melhorar", 'placeholder="Ganhar força, dormir melhor…"')}${c("comidas", "O que costuma comer e do que não gosta")}${c("acordar", "A que horas costuma acordar", 'type="time"')}${c("alergias", "Alergias e coisas que não come")}${c("condicoes", "Problemas de saúde ou lesões")}${c("medicacao", "Medicação habitual")}
      <h2 class="titulo-sec">Avisos</h2>
      ${blocoAvisos(d, meu)}
      <label class="interruptor"><span>Receber notificações</span><input type="checkbox" name="avisos" ${d.prefs.avisos === false ? "" : "checked"}></label>
      <label class="interruptor"><span>Lembrar de beber água</span><input type="checkbox" name="lembrar_agua" ${d.prefs.agua === false ? "" : "checked"}></label>
      <label class="interruptor"><span>Lembrar as refeições por registar</span><input type="checkbox" name="lembrar_refeicoes" ${d.prefs.lembrar_refeicoes === false ? "" : "checked"}></label>
      <label class="interruptor"><span>Lembrar a hora de deitar</span><input type="checkbox" name="lembrar_deitar" ${d.prefs.lembrar_deitar === false ? "" : "checked"}></label>
      <label class="interruptor"><span>Lembrar os remédios</span><input type="checkbox" name="lembrar_remedios" ${d.prefs.lembrar_remedios === false ? "" : "checked"}></label>
      <div class="par">${[["silencio_de", "Silêncio a partir das", 23], ["silencio_ate", "Até às", 8]].map(([k, t, p]) => `<label class="campo">${t}<select name="${k}">${[...Array(24).keys()].map((h) => `<option value="${h}" ${h === (d.prefs[k] ?? p) ? "selected" : ""}>${h}h</option>`).join("")}</select></label>`).join("")}</div>
      <h2 class="titulo-sec">Metas</h2><div class="par"><label class="campo">Passos por dia<input name="meta_passos" inputmode="numeric" value="${d.prefs.meta_passos ?? 8000}"></label><label class="campo">Horas de sono<input name="meta_sono" inputmode="numeric" value="${d.prefs.meta_sono ?? 8}"></label></div>
      <div class="linha-b"><button class="b forte largo">Guardar</button></div></form>`,
    app: () => `${cartaoInstalar()}<section class="cartao" style="--i:0"><h2>Língua</h2><label class="campo">Língua da app e das respostas<select id="lingua">${Object.entries(d.linguas).map(([k, t]) => `<option value="${k}" ${k === (d.prefs.lingua || "pt") ? "selected" : ""} data-nt>${t}</option>`).join("")}</select></label><p class="suave pequeno">As notificações chegam em português. Na primeira vez, a tradução demora uns segundos.</p>
      <label class="interruptor"><span>A equipa pode pesquisar na internet<br><small class="suave">As respostas demoram mais e trazem as fontes</small></span><input type="checkbox" id="internet" ${d.prefs.internet === false ? "" : "checked"}></label></section><section class="cartao" style="--i:0"><h2>Aspeto</h2><div class="temas" role="group" aria-label="Aspeto">${TEMAS.map(([k, t]) => `<button type="button" data-tema-escolha="${k}" data-tema="${k}" aria-pressed="${k === document.documentElement.dataset.tema}"><span class="amostra"><i></i><i></i><i></i></span>${t}</button>`).join("")}</div>
      <label class="campo">Tamanho da letra<select id="letra">${[["100%", "Normal"], ["112%", "Grande"], ["125%", "Muito grande"]].map(([k, t]) => `<option value="${k}" ${k === (localStorage.letra || "100%") ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <label class="interruptor"><span>Animações</span><input type="checkbox" id="mexe" ${calmo() ? "" : "checked"}></label></section>
      <section class="cartao" style="--i:1"><h2>Dados</h2><div class="linha-b"><button type="button" class="b" data-e>${exemplo ? "Sair dos dados de exemplo" : "Dados de exemplo"}</button>${exemplo ? '<button type="button" class="b" data-e2>Exemplo de alerta</button>' : '<a class="b" href="/api/copia" download>Descarregar cópia</a>'}</div>
      <p class="suave pequeno" style="margin-top:12px">Os dados ficam no seu servidor. Só vai para o Claude o que a equipa precisa para responder. O Vital não faz diagnósticos nem substitui um médico.</p></section>`,
  };
  return { classe: "medio", html: `<header class="cab"><h1>Definições</h1></header>
    <div class="segmentos" role="group" aria-label="Secção">${SECCOES.map(([k, t]) => `<button type="button" aria-pressed="${k === seccao}" data-seccao="${k}">${t}</button>`).join("")}</div>${corpo[seccao]()}`,
    ligar(r) {
      $$("[data-seccao]", r).forEach((b) => b.addEventListener("click", () => { seccao = b.dataset.seccao; mostrar(); }));
      $$("[data-agente]", r).forEach((b) => b.addEventListener("click", () => agente(eq, b.dataset.agente)));
      $$("[data-skill]", r).forEach((b) => b.addEventListener("click", () => skill(eq, b.dataset.skill)));
      $("#lingua", r)?.addEventListener("change", (e) => ocupar(null, async () => { await api("/api/prefs", { lingua: e.target.value }); await versao(); await mostrar(); }));
      $("#internet", r)?.addEventListener("change", (e) => ocupar(null, () => api("/api/prefs", { internet: e.target.checked })));
      $("#letra", r)?.addEventListener("change", (e) => letra(e.target.value));
      $("#mexe", r)?.addEventListener("change", (e) => movimento(e.target.checked));
      $("[data-l]", r)?.addEventListener("click", () => ocupar(null, ligarPulseira));
      $("[data-s]", r)?.addEventListener("click", (e) => ocupar(e.currentTarget, async () => { const x = await api("/api/sincronizar", {}); const f = Object.keys(x.erros || {}).length; nota(x.a_decorrer ? "Já está a atualizar." : f ? `Atualizado, mas ${f} tipos de dados falharam.` : "Atualizado."); await mostrar(); }));
      $("[data-e]", r)?.addEventListener("click", () => ocupar(null, () => porExemplo(!exemplo)));
      $("[data-e2]", r)?.addEventListener("click", () => ocupar(null, async () => { await api("/api/exemplo", { cenario: "alerta" }); desenhado = ""; await ir("hoje"); }));
      $$("[data-tema-escolha]", r).forEach((b) => b.addEventListener("click", () => { tema(b.dataset.temaEscolha); $$("[data-tema-escolha]", r).forEach((x) => x.setAttribute("aria-pressed", x === b)); }));
      $("form", r)?.addEventListener("submit", (e) => { e.preventDefault(); const f = new FormData(e.target); ocupar($("button.forte", e.target), async () => {
        await api("/api/perfil", { ...Object.fromEntries(f), avisos: f.has("avisos"), lembrar_agua: f.has("lembrar_agua"), lembrar_remedios: f.has("lembrar_remedios"), lembrar_deitar: f.has("lembrar_deitar"), lembrar_refeicoes: f.has("lembrar_refeicoes") }); nota("Guardado."); await mostrar(); }); });
    } };
}

/** Repor ou apagar pede sempre um segundo toque. */
function botaoRepor(x, tipo) {
  const b = $("[data-repor]", folha);
  b?.addEventListener("click", () => {
    if (!b.dataset.certo) { b.dataset.certo = 1; b.textContent = "Toque outra vez para confirmar"; return; }
    ocupar(b, async () => { await api("/api/equipa/repor", { tipo, id: x.id }); folha.close(); nota(x.original ? "Reposto." : "Apagado."); await mostrar(); });
  });
}
const repor = (x) => x && (x.original ? x.alterado : true) ? `<button type="button" class="b liso" data-repor>${x.original ? "Repor o original" : "Apagar"}</button>` : "";

function agente(eq, id) {
  const a = eq.agentes.find((x) => x.id === id);
  abrir(a ? a.nome : "Novo agente", `${a ? `<div class="linha-b"><button type="button" class="b forte largo" data-perguntar>Falar com este agente</button></div>` : ""}
    <form><label class="campo">Nome<input name="nome" required maxlength="40" value="${esc(a?.nome)}" autocomplete="off" placeholder="Fisioterapeuta"></label>
    <label class="campo">O que faz<input name="papel" required maxlength="80" value="${esc(a?.papel)}" autocomplete="off" placeholder="Dores e lesões"></label>
    <label class="campo">Instruções<small>Como deve pensar e responder</small><textarea name="texto" rows="7" required maxlength="6000">${esc(a?.texto)}</textarea></label>
    <fieldset class="escolhas"><legend>Skills</legend>${eq.skills.filter((s) => !s.fixa).map((s) => `<label><input type="checkbox" name="skills" value="${s.id}" ${a?.skills.includes(s.id) ? "checked" : ""}>${esc(nomeSkill(s.id))}</label>`).join("")}</fieldset>
    <label class="campo">Palavras que o chamam<small>Separadas por vírgulas</small><input name="palavras" value="${esc(a?.palavras.join(", "))}" autocomplete="off" placeholder="dor, joelho, costas"></label>
    <div class="linha-b"><button class="b forte">Guardar</button>${repor(a)}</div></form>`);
  $("[data-perguntar]", folha)?.addEventListener("click", () => { comQuem = id; folha.close(); ir("falar"); });
  botaoRepor(a, "agentes");
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); const f = new FormData(e.target); ocupar(e.submitter, async () => {
    await api("/api/equipa/agente", { ...Object.fromEntries(f), skills: f.getAll("skills"), id: a?.id }); folha.close(); nota("Guardado."); await mostrar(); }); });
}
function skill(eq, id) {
  const s = eq.skills.find((x) => x.id === id);
  if (s?.fixa) return abrir(nomeSkill(s.id), `<p class="suave">Estas regras protegem-no e valem para toda a equipa. Não se editam.</p><p class="texto" style="margin-top:12px">${esc(s.texto)}</p>`);
  abrir(s ? nomeSkill(s.id) : "Nova skill", `<form>${s ? "" : '<label class="campo">Nome<input name="nome" required maxlength="30" autocomplete="off" placeholder="Alongamentos"></label>'}
    <label class="campo">O que o agente deve saber fazer<textarea name="texto" rows="12" required maxlength="6000">${esc(s?.texto)}</textarea></label>
    <div class="linha-b"><button class="b forte">Guardar</button>${repor(s)}</div></form>${s ? "" : '<p class="suave pequeno" style="margin-top:12px">Depois de guardar, abra um agente e marque-a para ele a usar.</p>'}`);
  botaoRepor(s, "skills");
  $("form", folha).addEventListener("submit", (e) => { e.preventDefault(); ocupar(e.submitter, async () => {
    await api("/api/equipa/skill", { ...Object.fromEntries(new FormData(e.target)), id: s?.id }); folha.close(); nota("Guardado."); await mostrar(); }); });
}
async function porExemplo(v) {
  exemplo = v; sessionStorage.exemplo = v ? "1" : ""; noiteEscolhida = ""; desenhado = "";
  if (v) await api("/api/exemplo", { cenario: "bem" });
  $("#faixa-exemplo").hidden = !v; if (folha.open) folha.close(); await ir("hoje");
}

// ---------- ecrã: treino
const NOMES = { RUNNING: "Corrida", WALKING: "Caminhada", BIKING: "Bicicleta", STRENGTH_TRAINING: "Força", WEIGHTLIFTING: "Musculação", SOCCER: "Futebol", SWIMMING: "Natação", HIIT: "Intervalos", YOGA: "Ioga", HIKING: "Caminhada na serra", WORKOUT: "Treino" };
const ZONAS = [["light", "Leve", "var(--f-leve)"], ["moderate", "Moderada", "var(--f-rem)"], ["vigorous", "Forte", "var(--f-acordado)"], ["peak", "Máxima", "var(--c-pulso)"]];
async function treino() {
  const [t, s] = await Promise.all([api("/api/treino"), api("/api/serie?m=esforco&dias=14")]), cg = t.corpo.carga, ds = dias(s.inicio, s.fim);
  const zonas = (z) => z && Object.keys(z).length ? `<div class="zonas">${ZONAS.filter((k) => z[k[0]]).map((k) => `<i style="flex:${z[k[0]]};background:${k[2]}" title="${k[1]}: ${z[k[0]]} min"></i>`).join("")}</div><small class="suave">${ZONAS.filter((k) => z[k[0]]).map((k) => `${k[1]} ${z[k[0]]} min`).join(" · ")}</small>` : "";
  return { classe: "medio", html: `<header class="cab"><h1>Treino</h1></header>
    <section class="cartao heroi n-${t.corpo.nivel}" style="--i:0"><div class="heroi-txt"><h1><i class="luz"></i>${TREINO[t.corpo.treino] || "Ainda sem opinião"}</h1><p>${esc(t.corpo.texto)}</p>
    <div class="linha-b">${t.corpo.treino === "nada" ? "" : '<button type="button" class="b forte" data-pedir="Propõe-me o treino de hoje, de acordo com o meu estado.">Pedir o treino de hoje</button>'}<button type="button" class="b" data-pedir="Faz-me um plano de treino para os próximos 7 dias.">Plano da semana</button></div></div></section>
    <section class="cartao" style="--i:1"><div class="cab-sec"><h2>Esforço</h2><button type="button" class="b liso" data-m="esforco">Ver evolução</button></div><p><span class="enorme num" style="color:var(--c-esforco)">${conta("esforco", cg.sete)}</span> <span class="suave">min em 7 dias${cg.usual != null ? ` · o costume é ${n(cg.usual)}` : ""}</span></p><div id="g-esforco"></div></section>
    <section class="cartao" style="--i:2"><h2>Últimos treinos</h2>${t.treinos.length ? `<ul class="lista curta">${t.treinos.map((x) => `<li><div class="topo"><strong>${esc(NOMES[x.tipo] || x.nome || "Treino")}</strong><span class="suave">${data(x.data, { weekday: "short", day: "numeric", month: "short" })}</span></div><p class="suave num">${[`${x.minutos} min`, x.km && `${n(x.km, 1)} km`, x.pulso && `${n(x.pulso)} bpm em média`, x.kcal && `${n(x.kcal)} kcal`].filter(Boolean).map((v) => `<span class="junto">${v}</span>`).join(" · ")}</p>${zonas(x.zonas)}</li>`).join("")}</ul>${t.treinos.length > 5 ? `<button type="button" class="b liso" data-todos>Ver os ${t.treinos.length} treinos</button>` : ""}` : '<p class="vazio">Os treinos que a pulseira gravar aparecem aqui.</p>'}</section>`,
    ligar(r) {
      $("[data-todos]", r)?.addEventListener("click", (e) => { $(".lista.curta", r).classList.remove("curta"); e.currentTarget.remove(); });
      grafico($("#g-esforco", r), { pts: ds.map((d) => [d, s.valores[d] ?? null]), cor: "var(--c-esforco)", barras: true, nome: "Minutos de esforço por dia", fmt: (v) => `${n(v)} min`, rotulo: (d, curto) => data(d, curto ? undefined : { weekday: "long", day: "numeric", month: "long" }) });
    } };
}

// ---------- ecrã: comida
const AV = { boa: "Boa escolha", razoavel: "Razoável", fraca: "Pode melhorar" };
const kc = (r) => r.kcal_min === r.kcal_max ? `${n(r.kcal_min)} kcal` : `${n(r.kcal_min)} a ${n(r.kcal_max)} kcal`;
async function encolher(f) {
  let b; try { b = await createImageBitmap(f, { imageOrientation: "from-image" }); } catch { throw new Error("Não consegui abrir essa imagem. Tente tirar a fotografia outra vez."); }
  const k = Math.min(1, 1280 / Math.max(b.width, b.height)), c = document.createElement("canvas"); c.width = b.width * k; c.height = b.height * k;
  c.getContext("2d").drawImage(b, 0, 0, c.width, c.height); // redesenhar também apaga o local onde a foto foi tirada
  return new Promise((ok) => c.toBlob(ok, "image/jpeg", .85));
}
const local = (d) => new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
// Quando foi tirada: a data que vem dentro da fotografia (só a data, nada do local); sem ela, a do ficheiro.
async function quandoFoi(f) {
  let quando = null;
  try {
    const v = new DataView(await f.slice(0, 262144).arrayBuffer()), txt = (o, l) => String.fromCharCode(...new Uint8Array(v.buffer, o, l));
    for (let o = 0; o + 10 < v.byteLength; o++) {
      if (txt(o, 6) !== "Exif\0\0") continue;
      const t = o + 6, le = txt(t, 2) === "II", u16 = (p) => v.getUint16(t + p, le), u32 = (p) => v.getUint32(t + p, le);
      const procura = (dir, marca) => { for (let i = 0; i < u16(dir); i++) { const e = dir + 2 + i * 12; if (u16(e) === marca) return e; } return 0; };
      const d0 = u32(4), sub = procura(d0, 0x8769), e = (sub && procura(u32(sub + 8), 0x9003)) || procura(d0, 0x0132);
      const m = e && txt(t + u32(e + 8), 19).match(/^(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d)/);
      if (m) quando = new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5]);
      break;
    }
  } catch { /* fotografia sem data legível */ }
  if (!quando && f.lastModified) quando = new Date(f.lastModified);
  const agora = Date.now();
  return quando && quando <= agora + 6e4 && quando >= agora - 29 * 864e5 ? local(quando) : "";
}
async function guardarFoto(ficheiro) {
  const quando = await quandoFoi(ficheiro), foto = await encolher(ficheiro);
  try { await api("/api/refeicao", foto, quando ? { "X-Quando": quando } : {}); }
  catch (e) { folhaComida({ foto, quando }); throw e; } // a fotografia não se perde: fica pronta a enviar outra vez
  const q = quando ? new Date(quando) : new Date(), dia = q.toDateString() === new Date().toDateString() ? "hoje" : data(local(q).slice(0, 10));
  nota(`Guardada: ${dia}, ${hm(q.toISOString())}. Toque nela para mudar.`);
  diaComida = ""; await (atual === "comida" ? mostrar() : ir("comida"));
}
function fotografar(botao) {
  const i = document.createElement("input"); i.type = "file"; i.accept = "image/*"; i.hidden = true; i.id = "tirar-foto";
  $("#tirar-foto")?.remove(); document.body.append(i);
  i.addEventListener("change", () => i.files[0] && ocupar(botao, () => guardarFoto(i.files[0])).then(() => i.remove()));
  i.click();
}
let tComida, diaComida = "";
const HORA_DE = { "Pequeno-almoço": "08:30", "Almoço": "13:00", "Lanche": "17:00", "Jantar": "20:30" };
const PRINCIPAIS = ["Pequeno-almoço", "Almoço", "Jantar"];
const agoraLocal = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16); };
const tipoDeAgora = () => { const h = new Date().getHours() + new Date().getMinutes() / 60; return h >= 5 && h < 11 ? "Pequeno-almoço" : h >= 11 && h < 15.5 ? "Almoço" : h >= 18.5 ? "Jantar" : "Lanche"; };
const nomePrato = (r) => r.estado === "agua" ? "Água" : r.nome || r.nota || "Refeição";

// Uma só folha para registar: fotografia (opcional), que refeição, quando e uma nota.
function folhaComida({ tipo = tipoDeAgora(), quando = "", foto = null } = {}) {
  let escolhida = foto;
  abrir("Registar refeição", `<form id="f-comida">
    <input type="file" id="foto-c" accept="image/*" hidden><button type="button" class="foto-caixa"></button>
    <fieldset class="tipos"><legend class="saltar">Que refeição</legend>${Object.keys(HORA_DE).map((t) => `<label><input type="radio" name="tipo" value="${t}"${t === tipo ? " checked" : ""}><span>${t}</span></label>`).join("")}</fieldset>
    <label class="campo">Quando<input type="datetime-local" name="quando" value="${quando || agoraLocal()}" max="${agoraLocal()}"></label>
    <label class="campo">O que era?<small>Com fotografia é opcional.</small><input name="nota" autocomplete="off" maxlength="500" placeholder="Arroz com frango, prato cheio"></label>
    <div class="linha-b"><button class="b forte largo" data-guardar>Guardar</button></div></form>`);
  const f = $("#f-comida", folha), caixa = $(".foto-caixa", f), entrada = $("#foto-c", f);
  let mexeuHora = !!quando;
  const mostraFoto = () => (caixa.innerHTML = escolhida ? `<img src="${URL.createObjectURL(escolhida)}" alt="Fotografia escolhida"><span>Trocar</span>` : `${ico("foto")}<span>Juntar fotografia</span>`);
  mostraFoto();
  caixa.addEventListener("click", () => entrada.click());
  entrada.addEventListener("change", () => entrada.files[0] && ocupar(caixa, async () => {
    const q = await quandoFoi(entrada.files[0]); escolhida = await encolher(entrada.files[0]); mostraFoto();
    if (q && !mexeuHora) { f.quando.value = q; mexeuHora = true; }
  }));
  f.quando.addEventListener("input", () => (mexeuHora = true));
  f.addEventListener("submit", (e) => { e.preventDefault(); const nt = f.nota.value.trim(); if (!escolhida && !nt) return nota("Junte uma fotografia ou escreva o que comeu.");
    ocupar($("[data-guardar]", f), async () => {
      await api("/api/refeicao", escolhida || new Blob([]), { "X-Nota": encodeURIComponent(nt), "X-Tipo": encodeURIComponent(f.tipo.value), ...(mexeuHora ? { "X-Quando": f.quando.value } : {}) });
      folha.close(); nota("Guardada."); await (atual === "comida" ? mostrar() : ir("comida"));
    }); });
}

async function comida() {
  const d = await api("/api/comida"), feitas = d.refeicoes.filter((r) => r.estado === "pronta"), hojeR = d.refeicoes.filter((r) => r.data === d.hoje), prontas = hojeR.filter((r) => r.estado === "pronta");
  const soma = (k, l = prontas) => l.reduce((t, r) => t + (r[k] || 0), 0);
  clearTimeout(tComida); if (d.refeicoes.some((r) => r.estado === "a_ver")) tComida = setTimeout(() => atual === "comida" && !folha.open && mostrar(), 4000);
  const estado = (r) => r.estado === "a_ver" ? '<span class="suave pensar">A ver o que comeu…</span>' : r.estado === "falhou" ? '<span class="suave">Não consegui analisar. Toque para repetir.</span>' : r.estado === "nao_comida" ? '<span class="suave">Não me parece comida.</span>' : r.estado === "agua" ? `<span class="suave num">${r.agua_ml} ml somados à água</span>` : `<span class="suave num">${kc(r)}${r.agua_id ? ` · +${r.agua_ml} ml de água` : ""}</span>`;
  const prato = (r) => `<button type="button" class="prato" data-ref="${r.id}">${r.foto ? `<img src="/api/foto/${r.id}" alt="" loading="lazy">` : `<span class="sem">${ico("comida")}</span>`}<span><strong data-nt>${esc(nomePrato(r))}</strong><br><span class="suave pequeno">${r.tipo}, ${hm(r.quando)}</span><br>${estado(r)}</span></button>`;
  const slots = d.tipos.map((t) => {
    const l = hojeR.filter((r) => r.tipo === t && r.estado !== "agua").reverse();
    return `<li class="${l.length ? "feito" : ""}"><div class="slot-cab"><span class="marca" aria-hidden="true">${l.length ? "✓" : ""}</span><strong>${t}</strong>${l.length ? "" : '<span class="suave pequeno">por registar</span>'}<button type="button" class="b redondo" data-slot="${t}" aria-label="Juntar ao ${t.toLowerCase()}">${ico("mais")}</button></div>${l.map(prato).join("")}</li>`;
  }).join("");
  const macros = [["Proteína", soma("proteina_g"), 4, "var(--f-leve)"], ["Hidratos", soma("hidratos_g"), 4, "var(--f-rem)"], ["Gordura", soma("gordura_g"), 9, "var(--f-acordado)"]], totalM = macros.reduce((t, m) => t + m[1] * m[2], 0) || 1;
  const outros = [...new Set(d.refeicoes.map((r) => r.data))].filter((x) => diaComida ? x === diaComida : x !== d.hoje);
  const nomeDia = (x) => data(x, { weekday: "long", day: "numeric", month: "long" });
  return { classe: "estreito", html: `<header class="cab"><h1>Comida</h1>${d.seguidos ? `<span class="selo num">${d.seguidos} ${d.seguidos === 1 ? "dia" : "dias"} seguidos</span>` : ""}</header>
    <button type="button" class="fotografar" data-tirar style="--i:0">${ico("foto")}<span><strong>Fotografar a refeição</strong><small>${tipoDeAgora()}, agora</small></span></button>
    <div class="linha-b duas"><button type="button" class="b" data-escrever>Escrever sem foto</button><button type="button" class="b" data-esqueci>Esqueci-me de uma</button></div>
    ${d.costume.length ? `<section class="cartao" style="--i:1"><h2>Comi o mesmo</h2><div class="fichas costume">${d.costume.map((x) => `<button type="button" data-outra="${x.id}"><b data-nt>${esc(x.nome)}</b></button>`).join("")}</div></section>` : ""}
    <section class="cartao" style="--i:2"><h2>Hoje</h2><ul class="slots">${slots}</ul></section>
    <section class="cartao" style="--i:3"><h2>Últimos 7 dias</h2><div class="semana">${d.semana.map((x) => `<button type="button" data-dia="${x.data}" aria-pressed="${x.data === diaComida}" aria-label="${nomeDia(x.data)}: ${x.n} refeições"><span>${data(x.data, { weekday: "narrow" })}</span><b class="n${Math.min(x.n, 3)}">${x.n}</b></button>`).join("")}</div></section>
    ${prontas.length ? `<section class="cartao" style="--i:4"><h2>Hoje, em números</h2><p><span class="enorme num">${n(soma("kcal_min"))} a ${n(soma("kcal_max"))}</span> <span class="suave">kcal</span></p>
      <div class="zonas alta">${macros.map((m) => `<i style="flex:${m[1] * m[2] / totalM};background:${m[3]}"></i>`).join("")}</div><p class="pastilhas">${macros.map((m) => `<i style="--cor:${m[3]}">${m[0]} <b class="num">${n(m[1])} g</b></i>`).join("")}</p>
      <p class="suave pequeno">São estimativas pela fotografia.</p><div class="linha-b"><button type="button" class="b" data-pedir="Olha para as minhas refeições desta semana. O que posso melhorar já amanhã?">O que posso melhorar?</button></div></section>` : ""}
    ${feitas.length > 2 ? '<section class="cartao" style="--i:5"><h2>Calorias em 7 dias</h2><div id="g-comida"></div></section>' : ""}
    <section class="cartao" style="--i:6"><h2>${diaComida ? nomeDia(diaComida) : "Histórico"}</h2>${outros.length ? outros.map((x) => `<h3 class="dia-h">${diaComida ? "" : nomeDia(x)}</h3><ul class="lista">${d.refeicoes.filter((r) => r.data === x).map((r) => `<li>${prato(r)}</li>`).join("")}</ul>`).join("") : `<p class="vazio">${diaComida ? "Nada registado neste dia." : "Os dias anteriores aparecem aqui."}</p>`}
      ${diaComida ? '<div class="linha-b"><button type="button" class="b" data-neste>Juntar a este dia</button><button type="button" class="b liso" data-todos>Ver tudo</button></div>' : ""}</section>`,
    ligar(r) {
      const ds = d.semana.map((x) => x.data);
      if ($("#g-comida", r)) grafico($("#g-comida", r), { pts: ds.map((x) => { const l = feitas.filter((f) => f.data === x); return [x, l.length ? (soma("kcal_min", l) + soma("kcal_max", l)) / 2 : null]; }), cor: "var(--c-temp)", barras: true, nome: "Calorias por dia", fmt: (v) => `cerca de ${n(v)} kcal`, rotulo: (x, curto) => data(x, curto ? undefined : { weekday: "long", day: "numeric", month: "long" }) });
      const liga = (s, f) => $(s, r)?.addEventListener("click", f);
      liga("[data-tirar]", (e) => fotografar(e.currentTarget));
      liga("[data-escrever]", () => folhaComida());
      const ontem = () => { const d0 = new Date(); d0.setDate(d0.getDate() - 1); return new Date(d0 - d0.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
      liga("[data-esqueci]", () => folhaComida({ tipo: "Jantar", quando: ontem() + "T20:30" }));
      const nesse = (dia, tipo) => { const q = `${dia}T${HORA_DE[tipo]}`; return q < agoraLocal() ? q : agoraLocal(); };
      liga("[data-neste]", () => folhaComida({ tipo: "Almoço", quando: nesse(diaComida, "Almoço") }));
      liga("[data-todos]", () => { diaComida = ""; mostrar(); });
      $$("[data-slot]", r).forEach((b) => b.addEventListener("click", () => folhaComida({ tipo: b.dataset.slot, quando: b.dataset.slot === tipoDeAgora() ? "" : nesse(d.hoje, b.dataset.slot) })));
      $$("[data-dia]", r).forEach((b) => b.addEventListener("click", () => { diaComida = diaComida === b.dataset.dia || b.dataset.dia === d.hoje ? "" : b.dataset.dia; mostrar(); }));
      $$("[data-outra]", r).forEach((b) => b.addEventListener("click", () => ocupar(b, async () => { await api("/api/refeicao/outra_vez", { id: +b.dataset.outra }); nota("Registada."); await mostrar(); })));
      $$("[data-ref]", r).forEach((b) => b.addEventListener("click", () => prato_(d.refeicoes.find((x) => x.id === +b.dataset.ref))));
    } };
}
function prato_(r) {
  const ok = r.estado === "pronta";
  abrir(nomePrato(r), `${r.foto ? `<img class="foto-g" src="/api/foto/${r.id}" alt="Fotografia da refeição">` : ""}
    ${ok ? `<p style="margin-top:12px"><strong>${kc(r)}</strong>${r.corrigida ? " (corrigido por si)" : ""}</p><p class="suave num">Proteína ${n(r.proteina_g)} g, hidratos ${n(r.hidratos_g)} g, gordura ${n(r.gordura_g)} g</p>
      ${r.alimentos?.length ? `<table style="margin-top:12px"><tbody>${r.alimentos.map((a) => `<tr><th scope="row">${esc(a.nome)}</th><td>${esc(a.quantidade)}</td></tr>`).join("")}</tbody></table>` : ""}
      <p style="margin-top:14px">${esc(r.comentario)}</p>${r.melhorar ? `<p style="margin-top:8px"><strong>Para melhorar:</strong> ${esc(r.melhorar)}</p>` : ""}${r.duvida ? `<p class="suave pequeno" style="margin-top:8px">Não dá para ver: ${esc(r.duvida)}</p>` : ""}` : `<p style="margin-top:12px">${esc(r.erro || (r.estado === "a_ver" ? "Ainda a analisar." : r.estado === "agua" ? `${r.agua_ml} ml somados à água deste dia.` : "Não me parece comida."))}</p>`}
    <details><summary>Mudar quando foi: ${r.tipo || ""} ${data(r.data)}, ${hm(r.quando)}</summary><form id="f-quando"><label class="campo">Refeição<select name="tipo">${Object.keys(HORA_DE).map((t) => `<option${t === r.tipo ? " selected" : ""}>${t}</option>`).join("")}</select></label><label class="campo">Quando<input type="datetime-local" name="quando" value="${r.quando.slice(0, 16)}" max="${agoraLocal()}" required></label><div class="linha-b"><button class="b forte">Guardar</button></div></form></details>
    <details ${r.estado === "falhou" ? "open" : ""}><summary>Corrigir</summary><form id="f-corrigir"><label class="campo">Nome<input name="nome" value="${esc(r.nome || r.nota)}" autocomplete="off"></label><label class="campo">Calorias<input name="kcal" inputmode="numeric" value="${ok ? Math.round((r.kcal_min + r.kcal_max) / 2) : ""}" required></label><div class="linha-b"><button class="b forte">Guardar</button></div></form></details>
    <div class="linha-b">${ok ? '<button type="button" class="b forte" data-mesma>Comi o mesmo agora</button>' : ""}${ok || r.estado === "a_ver" || r.estado === "agua" ? "" : '<button type="button" class="b" data-rep>Analisar outra vez</button>'}<button type="button" class="b liso" data-apagar>Apagar refeição</button></div>`);
  const faz = (sel, rota) => $(sel, folha)?.addEventListener("click", (e) => {
    if (sel === "[data-apagar]" && !e.currentTarget.dataset.certo) { e.currentTarget.dataset.certo = 1; e.currentTarget.textContent = "Toque outra vez para apagar"; return; }
    ocupar(e.currentTarget, async () => { await api(rota, { id: r.id }); folha.close(); await mostrar(); }); });
  faz("[data-rep]", "/api/refeicao/repetir"); faz("[data-mesma]", "/api/refeicao/outra_vez"); faz("[data-apagar]", "/api/refeicao/apagar");
  $("#f-quando", folha).addEventListener("submit", (e) => { e.preventDefault(); const f = new FormData(e.target); ocupar(e.submitter, async () => { await api("/api/refeicao/quando", { id: r.id, tipo: f.get("tipo"), quando: f.get("quando") }); folha.close(); await mostrar(); }); });
  $("#f-corrigir", folha).addEventListener("submit", (e) => { e.preventDefault(); ocupar(e.submitter, async () => { await api("/api/refeicao/corrigir", { id: r.id, ...Object.fromEntries(new FormData(e.target)) }); folha.close(); await mostrar(); }); });
}

// ---------- ecrã: falar
let porPerguntar = "", comQuem = "", comIa = localStorage.ia || "normal", rascunho = "", conversaId = null, tResposta, ultimoEnvio = {};
const IAS = [["rapida", "Rápida"], ["normal", "Equilibrada"], ["profunda", "Profunda"]];
const SUGESTOES = ["Porque estou tão cansado?", "Como foi o meu sono esta noite?", "O que devo comer hoje?", "Posso treinar hoje?"];
// A resposta vem com listas, negritos e fontes: mostra-se arrumada, sem símbolos à vista.
function formatado(t) {
  const [corpo, fontes] = t.split(/\n\n(?:Fontes|Sources):\n/);
  const linha = (l) => comLigacoes(l).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  let h = "", itens = [];
  const fecha = () => { if (itens.length) h += `<ul>${itens.join("")}</ul>`; itens = []; };
  for (const l of corpo.split("\n")) {
    const m = l.match(/^\s*(?:[-•*]|\d+[.)])\s+(.*)/);
    if (m) itens.push(`<li>${linha(m[1])}</li>`);
    else if (l.trim()) { fecha(); h += `<p>${linha(l.replace(/^#{1,4}\s*/, ""))}</p>`; }
  }
  fecha();
  return h + (fontes ? `<details class="fontes"><summary>Fontes (${fontes.trim().split("\n").length})</summary>${fontes.trim().split("\n").map((u) => `<p>${comLigacoes(u)}</p>`).join("")}</details>` : "");
}
const anexoHtml = (a) => a.tipo.startsWith("image/") ? `<a href="/api/anexo/${a.id}" target="_blank" rel="noopener"><img class="mini-foto" src="/api/anexo/${a.id}" alt="${esc(a.nome)}"></a>` : `<a class="ficha-anexo" href="/api/anexo/${a.id}" download="${esc(a.nome)}">${ico("clip")}${esc(a.nome)}</a>`;

function mensagensHtml(d) {
  if (!d.mensagens.length) return `<div class="comeco"><p class="suave">A equipa responde já com os seus dados. Experimente:</p>${SUGESTOES.map((s) => `<button type="button" class="b largo" data-sugestao>${s}</button>`).join("")}</div>`;
  const nome = (q) => d.equipa.find((a) => a.id === q)?.nome || "Equipa", ultima = [...d.mensagens].reverse().find((x) => x.quem === "eu");
  return d.mensagens.map((x) => {
    if (x.quem !== "eu") return `<div class="msg"><p class="de">${esc(nome(x.quem))}</p><div class="texto" data-nt>${formatado(x.texto)}</div></div>`;
    let h = `<div class="msg eu">${x.anexos.map(anexoHtml).join("")}<p class="texto" data-nt>${esc(x.texto)}</p></div>`;
    if (x.estado === "a_responder") h += `<div class="msg espera" role="status"><span class="pontos"><i></i><i></i><i></i></span><span class="suave pequeno">${esc(x.fase || "A pensar")}</span></div>`;
    if (x.estado === "falhou") h += `<div class="msg falhou"><p>${esc(x.fase)}</p><button type="button" class="b" data-repetir="${x.id}">Tentar outra vez</button></div>`;
    // Só a pessoa marca que está doente: aqui apenas se oferece o botão.
    if (x === ultima && /\b(estou|ando)\b.{0,20}\b(doente|gripad|constipad)|\bcom (gripe|febre)\b/i.test(x.texto)) h += '<div class="linha-b"><button type="button" class="b forte" data-como="doente">Registar que estou doente</button></div>';
    return h;
  }).join("");
}

async function falar() {
  if (porPerguntar) conversaId = 0; // um pedido vindo de outro ecrã começa uma conversa nova
  const pedir = () => api("/api/conversa" + (conversaId === null ? "" : "?c=" + conversaId));
  const d = await pedir(); conversaId = d.conversa;
  const opcoes = (lista, sel) => lista.map(([k, t]) => `<option value="${k}"${k === sel ? " selected" : ""}>${esc(t)}</option>`).join("");
  return { classe: "estreito conversa", html: `<header class="cab"><h1>Conversa</h1><div class="cab-acoes"><button type="button" class="b redondo" data-historico aria-label="Conversas anteriores">${ico("historico")}</button><button type="button" class="b redondo" data-nova aria-label="Nova conversa">${ico("lapis")}</button></div></header>
    <div id="msgs">${mensagensHtml(d)}</div>
    <div class="compor"><div class="opcoes"><label>Quem<select data-quem>${opcoes([["", "Automático"], ...d.equipa.map((a) => [a.id, a.nome])], comQuem)}</select></label><label>IA<select data-ia>${opcoes(IAS, comIa)}</select></label></div>
      <div id="por-enviar" class="por-enviar"></div>
      <form class="escrever"><input type="file" id="anexar" accept="image/*,application/pdf,.txt,.csv,.md" multiple hidden><button type="button" class="b redondo" data-anexar aria-label="Juntar fotografia ou ficheiro">${ico("clip")}</button><textarea rows="1" aria-label="Pergunta" placeholder="Escreva a pergunta">${esc(rascunho)}</textarea><button class="b forte redondo" aria-label="Enviar">${ico("enviar")}</button></form></div>`,
    ligar(r) {
      const cx = $("textarea", r), f = $("form", r), msgs = $("#msgs", r), botao = $("button.forte", f), lista = $("#por-enviar", r);
      let desenhadas = msgs.innerHTML, visto = d;
      const fim = () => window.scrollTo({ top: document.body.scrollHeight });
      const cresce = () => { cx.style.height = "auto"; cx.style.height = cx.scrollHeight + "px"; };
      const vigiar = (lido) => { clearTimeout(tResposta); if (!lido.mensagens.some((x) => x.estado === "a_responder")) return;
        tResposta = setTimeout(async () => { if (atual !== "falar" || !msgs.isConnected) return; desenhar(await pedir().catch(() => null) || lido); }, 2000); };
      const aResponder = () => visto.mensagens.some((x) => x.estado === "a_responder");
      const desenhar = (novo) => { visto = novo; const h = mensagensHtml(novo); if (h !== desenhadas) { const emBaixo = scrollY + innerHeight > document.body.scrollHeight - 160; msgs.innerHTML = desenhadas = h; if (emBaixo) fim(); } vigiar(novo); };
      cx.addEventListener("input", () => { rascunho = cx.value; cresce(); });
      cx.addEventListener("focus", () => matchMedia("(pointer: coarse)").matches && document.body.classList.add("a-escrever"));
      cx.addEventListener("blur", () => setTimeout(() => document.body.classList.remove("a-escrever"), 150));
      cx.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && matchMedia("(pointer: fine)").matches) { e.preventDefault(); f.requestSubmit(); } });
      $("[data-quem]", r).addEventListener("change", (e) => (comQuem = e.target.value));
      $("[data-ia]", r).addEventListener("change", (e) => (comIa = localStorage.ia = e.target.value));
      $("[data-nova]", r).addEventListener("click", () => { conversaId = 0; desenhado = ""; mostrar(); });
      $("[data-historico]", r).addEventListener("click", () => ocupar(null, historico));
      msgs.addEventListener("click", (e) => {
        const s = e.target.closest("[data-sugestao]"), x = e.target.closest("[data-repetir]");
        if (s) { cx.value = s.textContent; f.requestSubmit(); }
        if (x) ocupar(x, async () => { await api("/api/perguntar/repetir", { id: +x.dataset.repetir }); desenhar(await pedir()); });
      });
      const desenhaAnexos = () => (lista.innerHTML = porEnviar.map((a, i) => `<button type="button" data-tirar="${i}" aria-label="Retirar ${esc(a.nome)}">${ico("clip")}${esc(a.nome)} ✕</button>`).join(""));
      desenhaAnexos();
      lista.addEventListener("click", (e) => { const b = e.target.closest("[data-tirar]"); if (b) { porEnviar.splice(+b.dataset.tirar, 1); desenhaAnexos(); } });
      $("[data-anexar]", r).addEventListener("click", () => $("#anexar", r).click());
      $("#anexar", r).addEventListener("change", (e) => ocupar($("[data-anexar]", r), async () => {
        for (const x of [...e.target.files].slice(0, 4 - porEnviar.length)) {
          const foto = x.type.startsWith("image/"), corpo = foto ? await encolher(x) : x;
          porEnviar.push(await api("/api/anexo", corpo, { "X-Nome": encodeURIComponent(x.name) })); desenhaAnexos();
        }
        e.target.value = "";
      }));
      f.addEventListener("submit", (e) => { e.preventDefault(); const t = cx.value.trim() || (porEnviar.length ? "Veja o que enviei." : ""); if (!t || botao.disabled) return;
        if (aResponder()) return nota("Ainda estou a responder à anterior. Envie a seguir.");
        ocupar(botao, async () => {
          // A mesma chave numa repetição depois de falhar a rede: a pergunta não fica duas vezes.
          if (ultimoEnvio.texto !== t) ultimoEnvio = { texto: t, chave: crypto.randomUUID() };
          const g = await api("/api/perguntar", { texto: t, agente: comQuem || null, ia: comIa, conversa: conversaId || null, chave: ultimoEnvio.chave, anexos: porEnviar.map((a) => a.id) });
          conversaId = g.conversa; ultimoEnvio = {}; porEnviar = []; rascunho = cx.value = ""; cresce(); desenhaAnexos();
          const provisoria = { id: g.id, quem: "eu", texto: t, anexos: [], estado: "a_responder", fase: "Enviada, à espera de ligação" };
          desenhar(await pedir().catch(() => ({ ...visto, mensagens: [...visto.mensagens, provisoria] }))); fim();
        }); });
      cresce(); if (d.mensagens.length) fim();
      vigiar(d);
      if (porPerguntar) { cx.value = porPerguntar; porPerguntar = ""; f.requestSubmit(); }
      if (abrirAnexo) { abrirAnexo = false; $("#anexar", r).click(); }
    } };
}

async function historico() {
  abrir("Conversas", `<input type="search" id="procura" class="procura" placeholder="Procurar" aria-label="Procurar nas conversas"><ul class="lista conversas" id="lista-conv"></ul>`);
  const alvo = $("#lista-conv", folha), procura = $("#procura", folha);
  const desenhar = async () => {
    const l = await api("/api/conversas?q=" + encodeURIComponent(procura.value));
    alvo.innerHTML = l.length ? l.map((k) => `<li data-id="${k.id}"${k.id === conversaId ? ' class="aberta"' : ""}><button type="button" class="abre"><strong data-nt>${esc(k.titulo)}</strong><span class="suave pequeno">${data(k.mexida.slice(0, 10))}, ${hm(k.mexida)}</span></button><button type="button" class="b liso" data-mudar>Nome</button><button type="button" class="b liso" data-apaga>Apagar</button></li>`).join("") : '<li class="vazio">Nenhuma conversa.</li>';
  };
  procura.addEventListener("input", () => ocupar(null, desenhar));
  alvo.addEventListener("click", (e) => {
    const li = e.target.closest("li[data-id]"); if (!li) return;
    const id = +li.dataset.id;
    if (e.target.closest(".abre")) { conversaId = id; folha.close(); desenhado = ""; return mostrar(); }
    if (e.target.closest("[data-mudar]")) {
      li.innerHTML = `<form><input maxlength="60" value="${esc($("strong", li).textContent)}" aria-label="Nome da conversa" required><button class="b forte">Guardar</button></form>`;
      $("form", li).addEventListener("submit", (ev) => { ev.preventDefault(); ocupar($("button", li), async () => { await api("/api/conversa/nome", { id, titulo: $("input", li).value }); await desenhar(); }); });
      return $("input", li).focus();
    }
    const x = e.target.closest("[data-apaga]");
    if (x && !x.dataset.certo) { x.dataset.certo = 1; x.textContent = "Apagar mesmo?"; return; }
    if (x) ocupar(x, async () => { await api("/api/conversa/apagar", { id }); if (id === conversaId) { conversaId = null; desenhado = ""; mostrar(); } await desenhar(); });
  });
  await desenhar();
}

// ---------- navegação
const ECRAS = { padroes: ["O que me faz bem e mal", padroes], memoria: ["O que a equipa sabe", saber], semana: ["A minha semana", semana], hoje: ["Hoje", hoje], sono: ["Sono", sono], dados: ["Dados", dados], treino: ["Treino", treino], comida: ["Comida", comida], falar: ["Falar", falar], definicoes: ["Definições", definicoes], recuperar: ["Doença", recuperar], recuperacao: ["Recuperação", recuperacao], mais: ["Mais", mais] };
// No telemóvel cabem cinco: Hoje, Sono, o botão +, Falar e Mais. No computador aparecem todos.
const NO_TEL = ["hoje", "comida", "falar", "mais"];
const ICONE = { definicoes: "roda", recuperar: "cura", recuperacao: "coracao", mais: "menu" };
const botaoNav = (k) => `<button type="button" data-ir="${k}" class="${k === "mais" ? "so-tel" : NO_TEL.includes(k) ? "" : "so-pc"}">${ico(ICONE[k] || k)}<span>${ECRAS[k][0]}</span></button>`;
const juntar = '<button type="button" class="juntar so-tel" data-juntar aria-label="Registar">' + ico("mais") + "</button>";
$("#nav").innerHTML = ["hoje", "recuperacao", "sono", "comida", "+", "falar", "mais", "recuperar", "dados", "treino", "definicoes"].map((k) => k === "+" ? juntar : botaoNav(k)).join("");
async function mostrar() {
  const eu = ++vez, alvo = atual;
  const espera = desenhado.startsWith(alvo) ? 0 : setTimeout(() => { if (eu === vez) { ecra.className = "estreito"; ecra.innerHTML = '<div class="esqueleto" aria-hidden="true"><i></i><i></i><i></i></div>'; } }, 250);
  try {
    const v = await ECRAS[alvo][1]();
    clearTimeout(espera);
    if (eu !== vez) return; // entretanto pediu-se outro ecrã
    // As entradas animadas só quando se muda de ecrã ou de noite: atualizar não deve piscar tudo outra vez.
    const chave = alvo + (alvo === "sono" ? noiteEscolhida : alvo === "dados" ? metrica + quantosDados : alvo === "definicoes" ? seccao : "");
    const novo = chave !== desenhado, y = scrollY;
    ecra.className = `${v.classe || ""} ${novo ? "entra" : ""}`; ecra.innerHTML = v.html; v.ligar?.(ecra);
    if (novo) contar(ecra); else window.scrollTo(0, y);
    desenhado = chave;
  } catch (e) {
    clearTimeout(espera);
    if (eu !== vez) return;
    ecra.innerHTML = `<div class="vazio"><p>${esc(e.message)}</p><div class="linha-b"><button type="button" class="b" data-ir="${alvo}">Tentar outra vez</button></div></div>`;
  }
  ecra.setAttribute("aria-busy", "false");
  semTeclado(); // redesenhar apaga o campo sem avisar
}
async function ir(k, empilhar = true) {
  if (k === "diario") { await ir("hoje", empilhar); return ocupar(null, () => queHouve()); }
  atual = ECRAS[k] ? k : "hoje";
  noiteEscolhida = ""; // entrar num ecrã mostra sempre a noite mais recente
  if (location.hash.slice(1) !== atual) history[empilhar ? "pushState" : "replaceState"](null, "", "#" + atual);
  $$("#nav button").forEach((b) => b.dataset.ir === atual ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  document.title = `${ECRAS[atual][0]} · Vital`; window.scrollTo(0, 0); await mostrar();
}
document.addEventListener("click", (e) => {
  if (e.target.closest("[data-juntar]")) return registarRapido();
  if (e.target.closest("[data-como]")) return ocupar(null, () => comoEstou(e.target.closest("[data-como]").dataset.como));
  if (e.target.closest("[data-avisos]")) return mostrarAvisos();
  const a = e.target.closest("[data-ir]"), m = e.target.closest("[data-m]"), p = e.target.closest("[data-pedir]");
  if (a) ir(a.dataset.ir); else if (m) ocupar(null, () => detalhe(m.dataset.m)); else if (p) { porPerguntar = p.dataset.pedir; ir("falar"); }
});
$("#sair-exemplo").addEventListener("click", () => ocupar(null, () => porExemplo(false)));
// Quase em tempo real: pede dados frescos à Google e redesenha. Nunca por cima de um formulário.
const VIVOS = ["hoje", "sono", "dados", "treino", "recuperacao"];
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").then(confirmarAvisos).catch(() => {});
  navigator.serviceWorker.addEventListener("message", (e) => { if (e.data?.ir) ir(e.data.ir); });
}
const semNumero = () => { if (!document.hidden) navigator.clearAppBadge?.().catch(() => {}); };
document.addEventListener("visibilitychange", semNumero); semNumero();
// Sem rede diz-se logo, em vez de parecer que a app avariou.
const rede = () => { $("#sem-rede").hidden = navigator.onLine; };
addEventListener("offline", rede); addEventListener("online", () => { rede(); refrescar(); }); // refrescar nunca passa por cima do que se está a escrever rede();
// Teclado aberto num telemóvel. Só se desfaz um instante depois: se fosse logo, o botão fugia debaixo do dedo.
const CAMPO = "main textarea, main input:not([type=checkbox], [type=radio], [type=file])";
const semTeclado = () => { if (!document.activeElement?.matches(CAMPO)) document.body.classList.remove("teclado"); };
document.addEventListener("focusin", (e) => { if (matchMedia("(pointer: coarse)").matches && e.target.matches(CAMPO)) document.body.classList.add("teclado"); });
document.addEventListener("focusout", () => setTimeout(semTeclado, 300));
async function refrescar() {
  if (document.hidden || folha.open || !VIVOS.includes(atual) || document.activeElement?.matches("input, textarea, select")) return;
  if (!exemplo) await api("/api/sincronizar", { rapido: true }).catch(() => {});
  if (!folha.open && VIVOS.includes(atual)) await mostrar();
}
document.addEventListener("visibilitychange", () => { refrescar(); if (!document.hidden) versao(); }); // ao voltar à app vê logo se há versão nova
setInterval(refrescar, 60e3);
versao();
setInterval(versao, 60e3);
let tLargura, largura = innerWidth;
addEventListener("resize", () => { if (innerWidth === largura) return; largura = innerWidth; clearTimeout(tLargura); tLargura = setTimeout(() => !folha.open && atual !== "falar" && mostrar(), 250); });

function letra(v) { localStorage.letra = v; document.documentElement.style.fontSize = v; }
letra(localStorage.letra || "100%");
tema(localStorage.tema || "aurora");
movimento(!calmo());
const q = new URLSearchParams(location.search);
if (q.has("ligada") || q.has("falhou")) { nota(q.get("falhou") || "Pulseira ligada. Os primeiros dados chegam dentro de um minuto."); history.replaceState(null, "", "/"); if (q.has("ligada")) { exemplo = false; sessionStorage.exemplo = ""; setTimeout(mostrar, 25000); } }
$("#faixa-exemplo").hidden = !exemplo;
// O «voltar» do telemóvel volta ao ecrã anterior; com uma folha aberta, fecha-a.
addEventListener("popstate", () => { if (folha.open) folha.close(); ir(location.hash.slice(1) || "hoje", false); });
ir(location.hash.slice(1) || "hoje", false).then(refrescar);
