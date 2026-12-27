// Outra língua: troca o texto que aparece no ecrã. Cada frase é traduzida uma vez no servidor e fica guardada.
// O que a pessoa escreve e o que os agentes respondem não se mexe ([data-nt]).
let ativa = "pt", pedir = null, t;
const cache = new Map(), fila = new Set();
const molde = (s) => { const nums = []; return [s.replace(/\d+(?:[ .,:h]\d+)*/g, (x) => `{${nums.push(x) - 1}}`), nums]; };
const repor = (s, nums) => s.replace(/\{(\d+)\}/g, (m, i) => nums[i] ?? m);
const salta = (el) => !el || el.closest("[data-nt], textarea, script, style, svg title");

function trocar(valor, aplicar) {
  const limpo = valor.trim();
  if (!/\p{L}{2}/u.test(limpo)) return;
  const [m, nums] = molde(limpo), ja = cache.get(m);
  if (ja !== undefined) { const novo = valor.replace(limpo, repor(ja, nums)); if (novo !== valor) aplicar(novo); }
  else fila.add(m);
}
function percorrer(raiz) {
  const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
  for (let x = w.nextNode(); x; x = w.nextNode()) if (!salta(x.parentElement) && !x.feito?.has?.(x.data)) trocar(x.data, (v) => { x.feito = new Set([v]); x.data = v; });
  for (const el of raiz.querySelectorAll?.("[placeholder], [aria-label]") || []) for (const a of ["placeholder", "aria-label"]) {
    const v = el.getAttribute(a);
    if (v && el.dataset.tr !== v) trocar(v, (novo) => { el.dataset.tr = novo; el.setAttribute(a, novo); });
  }
}
async function correr() {
  percorrer(document.body);
  if (!fila.size || !pedir) return;
  const lote = [...fila].slice(0, 80); lote.forEach((x) => fila.delete(x));
  try {
    const r = await pedir(lote);
    if (ativa === "pt") return;
    let houve = false;
    for (const [k, v] of Object.entries(r)) { cache.set(k, v); cache.set(v, v); houve = true; }
    if (houve) { percorrer(document.body); if (fila.size) agendar(); }
  } catch { /* fica em português */ }
}
const agendar = () => { clearTimeout(t); t = setTimeout(correr, 120); };
const olho = new MutationObserver(agendar);
export function lingua(nova, f) {
  if (nova === ativa) return;
  const voltar = ativa !== "pt";
  ativa = nova; pedir = f; cache.clear(); fila.clear();
  if (voltar) return location.reload();
  document.documentElement.lang = nova === "en" ? "en" : "pt-PT";
  olho.observe(document.body, { subtree: true, childList: true, characterData: true });
  agendar();
}
