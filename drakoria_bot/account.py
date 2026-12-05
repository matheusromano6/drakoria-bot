"""A pagina do Drakoria no IdleDeck: UMA conta controla a party inteira (4 personagens).
read() le tudo num unico evaluate; as acoes so' clicam no que foi mapeado ao vivo."""
import re
import time
from dataclasses import dataclass, field

from . import prey as prey_rules
from . import selectors as S

READ_JS = r"""() => {
  const txt = e => (e && (e.innerText || e.textContent) || '').trim();
  const vis = e => e && e.getBoundingClientRect().width > 0;
  const body = document.body ? document.body.innerText : '';
  const scene = document.querySelector('main.content > section');
  const out = {url: location.href, title: document.title, scene: scene ? String(scene.className) : '',
    hasGame: [...document.querySelectorAll('.td-member, .topbar-gold-balance')].some(vis),
    loginForm: vis(document.querySelector('input[type=password]')),
    landing: /Monte seu grupo|Jogar grátis|Já tenho conta/.test(body.slice(0, 3000)),
    error: /Error 10\d\d|Bad Gateway|Cloudflare|ERR_|This site can.t be reached/i.test(body.slice(0, 2000)),
    disconnected: /desconectad|conexão perdida|reconectando/i.test(body.slice(0, 4000)),
    members: [], gold: '', goldTitle: '', loot: null, backpack: '', premium: '', reserve: '', xph: '', profith: '',
    tracker: [], kills: {}, trackerTitles: [], stamina: '', difficulty: '', dest: '', modals: [], training: vis(document.querySelector('.house-hud-btn.danger'))};
  document.querySelectorAll('.td-member-main').forEach(m => {
    const lines = txt(m).split('\n').map(s => s.trim()).filter(Boolean);
    out.members.push(lines);
  });
  const g = document.querySelector('.topbar-gold-balance');
  out.gold = txt(g); out.goldTitle = g ? (g.title || g.getAttribute('aria-label') || '') : '';
  const gm = window.__drkMarket && window.__drkMarket.game;
  out.name = gm && gm.char ? (gm.char.name || '') : '';
  document.querySelectorAll('.td-title, header').forEach(h => {
    const t = txt(h).split('\n').map(s => s.trim());
    if (t[0] === 'Loot Pouch' && out.loot === null && /^\d+$/.test(t[1] || '')) out.loot = +t[1];
    if (t[0] === 'Backpack' && !out.backpack) out.backpack = t[1] || '';
  });
  const m = body.match(/\nConta\n([^\n]+)/); if (m) out.premium = m[1];
  const r = body.match(/Reserva offline\n([\d:]+)/); if (r) out.reserve = r[1];
  const x = body.match(/XP da Party\/h\n([^\n]+)/); if (x) out.xph = x[1];
  const p = body.match(/Lucro\/h\n([^\n]+)/); if (p) out.profith = p[1];
  document.querySelectorAll('.bestiary-tracker-row').forEach(t => { const m = (t.title || '').match(/^([^:]+):\s*([\d.]+)/);
    if (m) { out.tracker.push(m[1].trim()); out.kills[m[1].trim()] = +m[2].replace(/\./g, ''); }
    if (t.title) out.trackerTitles.push(t.title); });
  out.difficulty = txt(document.querySelector('.world-hunt-difficulty-control')).split('\n')[0] || '';
  const d = document.querySelector('.cp-dest'); out.dest = d ? (d.title || '') : '';
  const sm = [...document.querySelectorAll('.td-skill.resource-meter')].find(e => /^\s*Stamina/.test(e.innerText || ''));
  out.stamina = sm ? sm.innerText.replace(/\s+/g, ' ').trim() : '';
  document.querySelectorAll('.modal, .tibia-window, .workspace-window').forEach(w => {
    if (!vis(w)) return;
    const head = txt(w.querySelector('.tibia-window-brand, header')).split('\n')[0];
    if (head) out.modals.push(head);
  });
  return out;
}"""


PREY_SLOT_JS = r"""([index, rowSel, detailSel, creatureSel, rerollTitle]) => {
  // v1.18: lista de espacos a esquerda (.drk-prey-row) e detalhe do espaco SELECIONADO a direita.
  // Chamar depois de selecionar a linha: so o detalhe do espaco aberto traz criaturas e 'Trocar a lista'.
  const row = document.querySelectorAll(rowSel)[index];
  if (!row) return null;
  const text = (row.innerText || '').replace(/\s+/g, ' ').trim();
  const detail = document.querySelector(detailSel);
  const locked = /trancado/i.test(text);
  const selection = /Escolha sua presa/.test(text);
  const state = locked ? 'locked' : (selection ? 'selection' : 'active');
  // espaco ativo: nome pela imagem da criatura (alt) e tempo restante hh:mm:ss; sem nome = o bot nao troca essa prey
  const img = row.querySelector('img[alt]:not([alt=""])');
  const creature = state === 'active' && img ? img.getAttribute('alt') : '';
  const time = (text.match(/\d+:\d\d:\d\d/) || [''])[0];
  const options = state === 'selection' && detail ? Array.from(detail.querySelectorAll(creatureSel)).map(b => b.title) : [];
  const tool = detail ? Array.from(detail.querySelectorAll('button')).find(b => (b.title || '').startsWith(rerollTitle)) : null;
  return {index, state, creature, bonus: '', time, options,
          reroll_title: tool ? (tool.title || '') : '', reroll_text: tool ? (tool.innerText || '').replace(/\n/g, ' ') : '',
          reroll_enabled: !!tool && !tool.disabled};
}"""


# item 'Bosses / Chefes e Auto Boss' da aba Aventura do menu: clica no elemento VISIVEL mais interno com o texto
BOSSES_ITEM_JS = r"""() => {
  const els = [...document.querySelectorAll('*')].filter(e => e.offsetParent !== null
    && /Chefes e Auto Boss/.test(e.innerText || '') && e.getBoundingClientRect().width > 0);
  if (!els.length) return false;
  els.sort((a, b) => a.innerText.length - b.innerText.length);
  els[0].click();
  return true;
}"""


# item 'Quests / Missões e desafios' da aba Aventura do menu (mesmo esquema do BOSSES_ITEM_JS)
QUESTS_ITEM_JS = r"""() => {
  const els = [...document.querySelectorAll('*')].filter(e => e.offsetParent !== null
    && /Missões e desafios/.test(e.innerText || '') && e.getBoundingClientRect().width > 0);
  if (!els.length) return false;
  els.sort((a, b) => a.innerText.length - b.innerText.length);
  els[0].click();
  return true;
}"""

# filtro 'Todas' da janela Quests (clica se a janela abriu filtrada em 'Para fazer' etc.)
QUESTS_ALL_TAB_JS = r"""() => {
  const b = [...document.querySelectorAll('button')].find(x => x.offsetParent && /^Todas/.test(x.innerText.trim()));
  if (!b) return false;
  b.click();
  return true;
}"""

# detalhe da Warzone na janela Quests: progresso de hoje, botao de entrar e se esta fora de combate
WARZONE_DETAIL_JS = r"""() => {
  const d = document.querySelector('.qw-detail');
  if (!d || !/Warzone/.test(d.innerText || '')) return null;
  const txt = d.innerText;
  const m = txt.match(/Baús de hoje\s*(\d+) \/ (\d+)/);
  const btn = [...d.querySelectorAll('button')].find(b => /Entrar na arena|Em andamento/.test(b.innerText || ''));
  return {opened: m ? +m[1] : null, total: m ? +m[2] : null, label: btn ? btn.innerText.trim() : '',
          disabled: btn ? !!btn.disabled : true, fora: /Fora de combate/.test(txt)};
}"""

# a Warzone esta rodando? (painel no topo: 'Warzone I · Nome' + botao 'Abandonar')
WARZONE_RUNNING_JS = r"""() => {
  const btn = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === 'Abandonar' && b.offsetParent);
  if (!btn) return false;
  let root = btn;
  for (let i = 0; i < 3 && root.parentElement; i++) root = root.parentElement;
  return /Warzone/.test(root.innerText || '');
}"""


BOSS_TEXT_JS = r"""() => {
  const go = document.querySelector('button.bs-go');
  if (!go) return '';
  let root = go;
  for (let i = 0; i < 6 && root.parentElement; i++) { root = root.parentElement; if (root.innerText.length > 400) break; }
  return root.innerText;
}"""

TASKS_JS = r"""() => {
  const lines = e => (e.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
  const rows = {};
  document.querySelectorAll('.tibia-tasks-list .tibia-task-row').forEach(r => {
    const cls = String(r.className); const name = lines(r)[0];
    rows[name] = cls.includes('claimed') ? 'done' : cls.includes('accepted') ? 'active' : cls.includes('locked') ? 'locked' : 'available';
  });
  const active = [...document.querySelectorAll('.tibia-tasks-active .tibia-task-active')].map(a => {
    const l = lines(a); const pm = l.map(x => x.match(/^([\d.]+)\s*\/\s*([\d.]+)(\s|$)/)).find(Boolean);
    const deliver = [...a.querySelectorAll('button')].find(b => !b.classList.contains('tibia-task-cancel'));
    const have = pm ? +pm[1].replace(/\./g, '') : 0, need = pm ? +pm[2].replace(/\./g, '') : 0;
    return {name: l[0], have, need, deliver: !!deliver && !deliver.disabled, deliverText: deliver ? deliver.innerText.trim() : ''};
  });
  return {rows, active};
}"""


BESTIARY_JS = r"""async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const tiles = () => [...document.querySelectorAll('.bestiary-class-tile')];
  const known = tiles().map(t => t.innerText.replace(/\s+/g, ' ').trim()).filter(t => !/ 0 \//.test(' ' + t.split(' ').slice(-3).join(' ')));
  const out = [];
  for (const label of known) {
    const tile = tiles().find(x => x.innerText.replace(/\s+/g, ' ').trim() === label);
    if (!tile) continue;
    tile.click(); await wait(500);
    document.querySelectorAll('.bestiary-creature:not(.unknown)').forEach(c => out.push(c.title || ''));
    const back = [...document.querySelectorAll('.workspace-window button')].find(b => b.innerText.trim() === 'Voltar');
    if (back) { back.click(); await wait(350); }
  }
  return out;
}"""


# Imbuements (mapeado 21/10/2026): o motor do jogo (window.__drkMarket.game, capturado pelo hook do Market) le e aplica
# sem abrir janela - o mesmo game.applyImbuement que o botao 'Aplicar' da Imbuement Shrine chama.
IMB_STATE_JS = r"""(names) => {
  const g = window.__drkMarket && window.__drkMarket.game;
  if (!g || !g.char) return null;
  const bank = (g.state.bank && g.state.bank.items) || {}, inv = g.char.inventory || {};
  const count = (o, n) => { const k = Object.keys(o).find(k => k.toLowerCase() === n); return k ? Math.floor(+o[k] || 0) : 0; };
  return {
    gold: Math.floor(+g.char.gold || 0),
    counts: Object.fromEntries(names.map(n => [n, [count(inv, n), count(bank, n)]])),
    members: g.partyMembers().map(m => ({id: String(m.id), name: m.name, level: m.level,
      slots: Object.entries(m.equipment || {}).map(([slot, id]) => {
        const it = g.itemById(id);
        if (!it || !g.isImbuementEligible(it)) return null;
        const st = g.imbuementStatus(m, it);
        return {slot, item: it.name.replace(/(^|\s)\S/g, c => c.toUpperCase()), itemId: Number(it.id), kind: st.kind,
                cap: st.capacity, entries: st.entries.map(e => ({id: e.id, tier: e.tier, h: e.remainingMs / 3600000, auto: !!e.autoRenew}))};
      }).filter(Boolean)}))
  };
}"""

IMB_APPLY_JS = r"""([memberId, slot, itemId, imbId, tier, moves]) => {
  const g = window.__drkMarket && window.__drkMarket.game;
  if (!g) return {ok: false, msg: 'jogo indisponivel'};
  const m = g.partyMembers().find(x => String(x.id) === memberId);
  if (!m) return {ok: false, msg: 'personagem nao encontrado'};
  if (Number(m.equipment && m.equipment[slot]) !== Number(itemId)) return {ok: false, msg: 'o item do slot mudou'};
  for (const [name, qty] of moves) {
    const r = g.moveBankToInventory(name, qty);
    if (!r || r.ok === false) return {ok: false, msg: 'tirar ' + name + ' do depot: ' + ((r && r.msg) || 'falhou')};
  }
  const r = g.applyImbuement(m, itemId, imbId, tier, 'materials');
  return {ok: !!(r && r.ok), msg: (r && r.msg) || ''};
}"""

IMB_PROTECT_JS = r"""(names) => {
  const g = window.__drkMarket && window.__drkMarket.game;
  if (!g) return false;
  for (const n of names) { g.setLootFilter(n, true); g.setLootSellFilter(n, false); }
  return true;
}"""

# Loot de todas as criaturas do jogo: {material: {criatura_minuscula: chance 0..1}} so' dos materiais pedidos
DROPS_JS = r"""async (names) => {
  const app = [...document.scripts].map(s => s.src).find(s => /\/js\/app\.js/.test(s)) || '';
  const build = (app.match(/\?build=[^&]+/) || [''])[0];
  const data = await (await fetch('/data/runtime-monsters-v17.json' + build)).json();
  const list = Array.isArray(data) ? data : (data.monsters || Object.values(data));
  const out = Object.fromEntries(names.map(n => [n, {}]));
  for (const mon of list) for (const l of (mon.loot || [])) {
    const n = String(l.name || '').toLowerCase();
    if (out[n]) out[n][String(mon.name).toLowerCase()] = Math.max(out[n][String(mon.name).toLowerCase()] || 0, (+l.chance || 0) / 100000);
  }
  return out;
}"""


HUNT_CATALOG_JS = r"""async () => {
  const app = [...document.scripts].map(s => s.src).find(s => /\/js\/app\.js/.test(s)) || '';
  const build = (app.match(/\?build=[^&]+/) || [''])[0];
  const ov = await import('/System/Hunts/hunt-catalog-overrides.js' + build);
  const get = async (name) => (await fetch('/data/' + name + '.json' + build)).json();
  const [v1, premium] = await Promise.all([get('v1-content'), get('premium-hunts-test')]);
  return ov.applyHuntCatalogOverrides([...(v1.hunts || []), ...(premium.hunts || [])])
    .filter(h => h.enabled !== false && !h.hiddenReason)
    .map(h => ({id: h.id, name: h.name, level: h.minLevel, city: h.city || '', creatures: h.monsters || []}));
}"""


@dataclass
class Member:
    name: str
    role: str = ""
    level: int = 0
    xp_pct: int = 0
    hp: int = 0
    hp_max: int = 0


@dataclass
class State:
    phase: str = "unknown"           # hunting | house (treinando) | house_idle | city | login | error | unknown
    name: str = ""                   # nome do personagem desta conta
    members: list = field(default_factory=list)
    gold: str = ""
    loot_items: int = None
    backpack: str = ""
    premium: bool = False
    reserve: str = ""
    xp_hour: str = ""
    profit_hour: str = ""
    tracker: list = field(default_factory=list)     # criaturas do rastreador (identifica a caça)
    kills: dict = field(default_factory=dict)       # criatura -> abates no bestiario (qual aparece mais)
    tracker_titles: list = field(default_factory=list)  # 'Troll: 4 de 250 kills · faltam 246' (meta do bestiary)
    stamina: float = None            # horas de stamina de caça (maximo 42); None = nao lida
    difficulty: str = ""
    dest: str = ""                   # proxima caça na cidade
    modals: list = field(default_factory=list)

    @property
    def gold_value(self):
        return parse_gold(self.gold)

    @property
    def level(self):
        return min((m.level for m in self.members), default=0)


def _int(text):
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else 0


def parse_gold(text):
    """'500' -> 500, '4,9k' -> 4900, '1,2kk' / '1,2m' -> 1200000 (o topo arredonda)."""
    t = (text or "").strip().lower().replace(" ", "")
    if not re.search(r"\d", t):
        return None
    mult = 1
    if t.endswith("kk") or t.endswith("m"):
        mult, t = 1_000_000, t.rstrip("km")
    elif t.endswith("k"):
        mult, t = 1000, t[:-1]
    try:
        if mult > 1:
            return int(float(t.replace(".", "").replace(",", ".")) * mult)
        return int(re.sub(r"[^\d]", "", t) or 0)
    except ValueError:
        return None


def parse_stamina(text):
    """'Stamina 23:07:40' -> 23.13 (horas); None se nao achar."""
    m = re.search(r"(\d+):(\d\d)(?::(\d\d))?", text or "")
    if not m:
        return None
    return int(m.group(1)) + int(m.group(2)) / 60 + int(m.group(3) or 0) / 3600


def parse_member(lines):
    """['MRKina', 'TANK', 'Lv 8 · 17%', '185/185', '75/75'] -> Member."""
    mem = Member(name=lines[0] if lines else "?")
    for line in lines[1:]:
        lv = re.match(r"Lv\s*([\d.]+)\s*·\s*(\d+)%", line)
        if lv:
            mem.level, mem.xp_pct = _int(lv.group(1)), int(lv.group(2))
        elif re.fullmatch(r"[A-Z]{2,6}", line) and not mem.role:
            mem.role = line
        elif "/" in line and not mem.hp_max:
            a, _, b = line.partition("/")
            mem.hp, mem.hp_max = _int(a), _int(b)
    return mem


def parse_state(raw):
    st = State(gold=raw.get("gold", ""), loot_items=raw.get("loot"), backpack=raw.get("backpack", ""),
               reserve=raw.get("reserve", ""), xp_hour=raw.get("xph", ""), profit_hour=raw.get("profith", ""),
               tracker=list(raw.get("tracker") or []), kills=dict(raw.get("kills") or {}),
               tracker_titles=list(raw.get("trackerTitles") or []), stamina=parse_stamina(raw.get("stamina")),
               difficulty=raw.get("difficulty", ""),
               modals=list(raw.get("modals") or []))
    st.premium = "premium" in (raw.get("premium") or "").casefold()
    st.name = raw.get("name") or ""
    dest = re.match(r"Próximo destino:\s*([^·]+)", raw.get("dest") or "")
    st.dest = dest.group(1).strip() if dest else ""
    st.members = [parse_member(lines) for lines in raw.get("members") or [] if lines]
    scene = raw.get("scene") or ""
    if raw.get("error") and not raw.get("hasGame"):
        st.phase = "error"
    elif raw.get("disconnected"):
        st.phase = "error"
    elif not raw.get("hasGame") and (raw.get("loginForm") or raw.get("landing")):
        st.phase = "login"
    elif S.SCENE_HUNTING in scene:
        st.phase = "hunting"
    elif S.SCENE_HOUSE in scene:
        st.phase = "house" if raw.get("training") else "house_idle"
    elif S.SCENE_CITY in scene:
        st.phase = "city"
    return st


class Account:
    def __init__(self, page, log=print):
        self.page = page
        self.log = log
        self.state = State()

    @property
    def name(self):
        return self.state.members[0].name if self.state.members else ""

    # ------------------------------------------------------------ leitura
    def read(self):
        self.state = parse_state(self.page.evaluate(READ_JS))
        return self.state

    # ------------------------------------------------------------ util
    def _js_click(self, selector, visible=False):
        return self.page.evaluate("""([s, visible]) => { const e = [...document.querySelectorAll(s)]
                 .find(e => !visible || e.getBoundingClientRect().width > 0);
                 if (!e) return false; e.click(); return true; }""", [selector, visible])

    def _click_text(self, scope, pattern):
        """Clica o 1o botao VISIVEL dentro de 'scope' cujo texto casa com o regex."""
        return self.page.evaluate(
            """([scope, pattern]) => { const r = new RegExp(pattern);
               const b = [...document.querySelectorAll(scope + ' button')].find(b => b.getBoundingClientRect().width > 0
                         && !b.disabled && r.test((b.innerText || '').trim()));
               if (!b) return false; b.click(); return true; }""", [scope, pattern])

    def _wait(self, fn, timeout=8.0, step=0.25):
        end = time.time() + timeout
        while time.time() < end:
            if fn():
                return True
            time.sleep(step)
        return False

    def close_windows(self):
        self.page.evaluate("""s => document.querySelectorAll(s).forEach(b => {
            if (b.getBoundingClientRect().width > 0 && /Fechar|×/.test((b.title || '') + (b.getAttribute('aria-label') || '') + b.innerText)) b.click(); })""",
                           S.WINDOW_CLOSE)
        time.sleep(0.3)

    def dismiss_popups(self):
        """Relatorio offline / avisos: clica so' botoes inofensivos (Coletar e continuar, OK, Continuar...).
        NUNCA fecha outras janelas: podem ser do usuario (20/10: o bot fechava a lista de caças que o usuario abria)."""
        if self._js_click(S.OFFLINE_COLLECT, visible=True):
            return "relatório offline coletado"
        if self._click_text(".modal", S.DISMISS_TEXT):
            return "aviso fechado"
        return None

    def reload(self):
        self.page.goto("https://jogo." + S.GAME_HOST + "/", wait_until="domcontentloaded", timeout=45000)

    # ------------------------------------------------------------ caça
    def open_picker(self):
        self.close_windows()
        self.page.evaluate("s => document.querySelector(s).click()", S.NAV.format("hunt"))
        if not self._wait(lambda: self.page.locator(S.PICKER).is_visible(), 6):
            raise RuntimeError("a janela 'Escolher Hunt' nao abriu")
        self.page.evaluate("s => document.querySelector(s).click()", S.PICKER_BAND_ALL)
        time.sleep(0.4)

    def _pick_act(self, act):
        """Aba 'Ato I' / 'Ato II' da janela de caça (muda quais dificuldades aparecem). Devolve False se nao achou a aba."""
        if not act:
            return True
        clicked = self.page.evaluate("""(name) => { const a = [...document.querySelectorAll('button.hcd-act')]
            .find(x => x.offsetParent && (x.innerText || '').trim() === name); if (!a) return false; a.click(); return true; }""", act)
        if clicked:
            time.sleep(0.5)   # o jogo redesenha a lista de dificuldades do ato escolhido
        return clicked

    def change_difficulty(self, diff, act=None):
        """Botao ALTERAR (topo) -> 'Ajuste sua caçada': troca SO a dificuldade (e o ato), sem mexer na caça nem no Builder."""
        dialog = "() => [...document.querySelectorAll('*')].some(e => e.children.length === 0 && (e.textContent||'').trim() === 'Ajuste sua caçada' && e.offsetParent)"
        if not self.page.evaluate(dialog):
            self.close_windows()
            self.page.evaluate("() => { const b = document.querySelector('.world-hunt-difficulty-control'); if (b) b.click(); }")
            if not self._wait(lambda: self.page.evaluate(dialog), 5):
                raise RuntimeError("janela 'Ajuste sua caçada' nao abriu")
        find = """(name) => { const o = [...document.querySelectorAll('button.hcd-option')].find(x => x.offsetParent &&
            (x.innerText || '').split('\\n')[0].trim() === name); if (!o) return false; o.click(); return true; }"""
        self._pick_act(act)
        picked = self.page.evaluate(find, diff)
        if not picked:   # sem ato escolhido: algumas dificuldades ficam no Ato II
            self.page.evaluate("() => { const a = [...document.querySelectorAll('button.hcd-act')].find(x => (x.innerText||'').trim() === 'Ato II'); if (a) a.click(); }")
            time.sleep(0.5)
            picked = self.page.evaluate(find, diff)
        if not picked:
            self.page.evaluate("() => { const c = [...document.querySelectorAll('button')].find(x => x.offsetParent && (x.innerText||'').trim() === 'Cancelar'); if (c) c.click(); }")
            raise RuntimeError(f"dificuldade '{diff}' nao esta na janela")
        time.sleep(0.4)
        self.page.evaluate("() => { const b = document.querySelector('button.hcd-confirm'); if (b) b.click(); }")
        current = "() => (document.querySelector('.world-hunt-difficulty-control') || {}).innerText || ''"
        if not self._wait(lambda: diff in self.page.evaluate(current), 15):   # o jogo pode levar uns segundos pra aplicar
            raise RuntimeError(f"dificuldade nao mudou para '{diff}'")
        return True

    def best_hunt(self):
        """Nome da caça marcada pelo jogo como 'Melhor escolha' pro level da party."""
        self.open_picker()
        try:
            return self.page.evaluate("""s => { const f = document.querySelector(s); const t = f && f.closest('.hw-tile');
                                          return t ? t.querySelector('strong').innerText.trim() : ''; }""", S.PICKER_BEST)
        finally:
            self.close_windows()

    def start_hunt(self, hunt, difficulty="Normal", act=None):
        """Escolher Hunt -> card da caça -> Caçada online -> ato -> dificuldade -> Entrar na caçada."""
        self.open_picker()
        # a janela se redesenha o tempo todo (20/10: campo e botoes 'somem' no meio do click do Playwright):
        # tudo por JS no elemento do momento. Busca: valor + evento 'input' (o mesmo que digitar).
        self.page.evaluate("""([sel, text]) => { const box = document.querySelector(sel); if (!box) return;
            box.focus(); box.value = text; box.dispatchEvent(new Event('input', {bubbles: true}));
            box.dispatchEvent(new Event('change', {bubbles: true})); }""", [S.PICKER + " " + S.PICKER_SEARCH, hunt])
        pick = """([tileSel, mainSel, startSel, name]) => {
            const tile = [...document.querySelectorAll(tileSel)].find(t => (t.querySelector('strong')?.innerText || '').trim().toLowerCase() === name.toLowerCase());
            if (!tile) return 'sem card';
            if (!tile.classList.contains('is-selected')) { tile.scrollIntoView({block: 'center'}); tile.querySelector(mainSel)?.click(); return 'selecionou'; }
            const start = document.querySelector(startSel);
            if (!start) return 'sem botao';
            return start.disabled ? 'desabilitado' : 'pronto'; }"""
        state = ""
        for _ in range(12):
            time.sleep(0.5)
            state = self.page.evaluate(pick, [S.PICKER_TILE, S.PICKER_TILE_MAIN, S.PICKER + " " + S.PICKER_START, hunt])
            if state in ("pronto", "desabilitado"):
                break
        if state != "pronto":
            self.close_windows()
            raise RuntimeError(f"caça '{hunt}': {state if state != 'sem card' else 'nao encontrada na lista'}")
        # o jogo redesenha a janela o tempo todo (o botao 'some' no meio do click do Playwright, visto 20/10):
        # clica o elemento do momento via JS e confere se a janela de dificuldade abriu; tenta 3x
        for _ in range(3):
            self._js_click(S.PICKER + " " + S.PICKER_START, visible=True)
            if self._wait(lambda: self.page.locator(S.DIFF_WINDOW).is_visible(), 3):
                break
        else:
            raise RuntimeError("a janela 'Prepare sua caçada' nao abriu")
        if act and not self._pick_act(act):
            self.log(f"ato '{act}' nao encontrado na janela: usando o selecionado")
        clicked = self.page.evaluate("""([sel, name]) => {
            const o = [...document.querySelectorAll(sel)].find(e => (e.innerText || '').trim().startsWith(name) && !e.disabled);
            if (!o) return false; o.click(); return true; }""", [S.DIFF_OPTION, difficulty])
        if not clicked:
            self.log(f"dificuldade '{difficulty}' indisponivel{' no ' + act if act else ''}: usando a selecionada")
        time.sleep(0.3)
        self._js_click(S.DIFF_CONFIRM, visible=True)
        if not self._wait(lambda: S.SCENE_HUNTING in (self.page.evaluate(
                "s => (document.querySelector(s) || {}).className || ''", S.SCENE) or ""), 12):
            raise RuntimeError("nao entrou na caçada")

    def _game_hook(self):
        from .market.api import HOOK_JS
        status = self.page.evaluate(HOOK_JS)
        if status != "ok":
            raise RuntimeError(status)

    def read_formation(self):
        """Vocacoes (chaves de exercise.WEAPON) dos personagens na formacao da Party. Abre 'Configurar formação' e fecha
        sem mudar nada (se a janela ja estava aberta, deixa como estava)."""
        from .exercise import vocation_key
        was_open = self.page.locator(".pf-panel").first.is_visible() if self.page.locator(".pf-panel").count() else False
        if not was_open:
            if not self.page.evaluate("() => { const b = document.querySelector('button.td-config'); if (!b) return false; b.click(); return true; }"):
                raise RuntimeError("botao 'Configurar formação' nao achado")
            if not self._wait(lambda: self.page.locator(".pf-panel").first.is_visible(), 5):
                raise RuntimeError("janela de formação nao abriu")
            time.sleep(0.3)
        try:
            texts = self.page.evaluate("() => [...document.querySelectorAll('.pf-card.in .pf-copy small')].map(e => e.textContent.trim())")
        finally:
            if not was_open:
                self._close_formation()
        return [k for k in (vocation_key(t) for t in texts) if k]

    def _close_formation(self):
        """Fecha a janela de formacao sem salvar nada. O 'x' (aria 'Fechar formação da Party') fica no cabecalho da janela,
        FORA de .pf-panel (por isso a versao antiga nunca fechava). Se nao fechar, Escape."""
        def closed():
            return self.page.locator(".pf-panel").count() == 0 or not self.page.locator(".pf-panel").first.is_visible()
        self.page.evaluate("() => { const b = document.querySelector('button[aria-label=\"Fechar formação da Party\"]'); if (b) b.click(); }")
        if not self._wait(closed, 3):
            self.page.keyboard.press("Escape")
            self._wait(closed, 2)

    def exercise_read(self):
        """Formacao (vocacoes ativas), stamina da conta, e por arma: preco na loja e durables na mochila (sem comprar)."""
        from .exercise import READ_JS, SHOP, WEAPON
        self._game_hook()
        vocations = self.read_formation()
        weapons = sorted({WEAPON[k] for k in vocations})
        if not weapons:
            return {"error": "nenhum personagem com arma de exercicio na formacao", "vocations": vocations}
        info = self.page.evaluate(READ_JS, [SHOP, weapons])
        info["vocations"] = vocations
        return info

    def buy_exercise(self, weapon, qty, reserve_gold):
        """Compra 'qty' durables da arma da vocacao deste personagem (Loja da Cidade, motor do jogo)."""
        from .exercise import BUY_JS, SHOP
        self._game_hook()
        return self.page.evaluate(BUY_JS, [SHOP, weapon, int(qty), int(reserve_gold)])

    def atlas(self, reserve_gold, apply=False):
        """Atlas Celestial de todos os personagens da conta, pelo motor do jogo (sem janela)."""
        from . import atlas
        self._game_hook()
        return atlas.run(self.page, reserve_gold, apply)

    def read_imbuements(self, names):
        """Set, imbuements e materiais (mochila, depot) da party, sem janela. names = materiais em minusculas."""
        self._game_hook()
        data = self.page.evaluate(IMB_STATE_JS, list(names))
        if not data:
            raise RuntimeError("motor do jogo indisponivel")
        data["counts"] = {k: tuple(v) for k, v in data["counts"].items()}
        return data

    def apply_imbuement(self, member_id, slot, item_id, imb_id, tier, moves):
        """Tira do depot o que faltar na mochila (moves [(nome, qtd)]) e aplica com materiais. Erro -> RuntimeError."""
        self._game_hook()
        res = self.page.evaluate(IMB_APPLY_JS, [member_id, slot, item_id, imb_id, int(tier), [list(m) for m in moves]])
        if not res.get("ok"):
            raise RuntimeError(res.get("msg") or "nao aplicou")
        return res.get("msg")

    def protect_materials(self, names):
        """Coletar e NUNCA vender esses materiais (filtros da Loot Pouch)."""
        self._game_hook()
        return self.page.evaluate(IMB_PROTECT_JS, list(names))

    def read_drops(self, names):
        return self.page.evaluate(DROPS_JS, list(names))

    def read_hunt_catalog(self):
        """Catalogo de caças do PROPRIO jogo, sem abrir janela: v1-content + premium-hunts-test passados pela funcao do
        jogo applyHuntCatalogOverrides (a mesma da lista 'Escolher Hunt'). [{id, name, level, city, creatures}]"""
        return self.page.evaluate(HUNT_CATALOG_JS)

    def current_hunt(self):
        """Nome da caça atual pela janela 'Detalhes das criaturas' (o rastreador pode estar mostrando as tasks)."""
        if not self._js_click(S.HUNT_DETAILS):
            raise RuntimeError("botao 'Detalhes das criaturas' nao encontrado")
        try:
            if not self._wait(lambda: self.page.locator(S.HUNT_DETAILS_WINDOW).first.is_visible(), 5):
                raise RuntimeError("janela de detalhes da caça nao abriu")
            head = self.page.locator(S.HUNT_DETAILS_WINDOW + " .tibia-window-brand").first.inner_text()
            return head.split("\n")[0].strip()
        finally:
            self.close_windows()

    def start_training(self):
        """Cidade/house -> 'Treino Online' (vai pra house e ja treina). Na house parada, o mesmo item volta a treinar."""
        if not self._js_click(S.TRAIN_ONLINE):
            raise RuntimeError("item de menu 'Treino Online' nao encontrado")
        if not self._wait(lambda: self.page.locator(S.HOUSE_STOP).first.is_visible(), 10):
            raise RuntimeError("nao comecou a treinar")

    def leave_hunt(self):
        """Caçando -> 'Retornar para Thais' (confirma se o jogo pedir)."""
        if not self._js_click(S.HUNT_EXIT, visible=True):
            raise RuntimeError("botao 'Retornar para Thais' nao encontrado")
        time.sleep(0.8)
        self._click_text(".modal", r"^(Retornar|Confirmar|Sim|Voltar|Sair)")
        if not self._wait(lambda: S.SCENE_HUNTING not in (self.page.evaluate(
                "s => (document.querySelector(s) || {}).className || ''", S.SCENE) or ""), 15):
            raise RuntimeError("nao saiu da caça")

    def stop_training(self):
        if not self._js_click(S.HOUSE_STOP):
            raise RuntimeError("botao 'Parar' do treino nao encontrado")
        self._wait(lambda: not self.page.locator(S.HOUSE_STOP).is_visible(), 6)

    def leave_house(self):
        if not self._js_click(S.HOUSE_LEAVE):
            raise RuntimeError("botao 'Sair da house' nao encontrado")
        if not self._wait(lambda: S.SCENE_HOUSE not in (self.page.evaluate(
                "s => (document.querySelector(s) || {}).className || ''", S.SCENE) or ""), 10):
            raise RuntimeError("nao saiu da house")

    # ------------------------------------------------------------ loot
    @staticmethod
    def _toggle(box):
        # clique via JS: o <i> do checkbox cobre o input e o click() normal estoura timeout
        box.evaluate("el => el.click()")

    def loot_settings(self, auto_sell):
        """Auto Sell do rodape da Loot Pouch (sempre visivel na pagina, sem abrir janela). None = nao mexe.
        Protecao de boss/Task nao tem mais checkbox: o jogo guarda sozinho. Devolve o que mudou."""
        changed = []
        if auto_sell is None:
            return changed
        box = self.page.locator(S.LOOT_AUTOSELL_INPUT).first
        if box.count() == 0:
            raise RuntimeError("rodape da Loot Pouch (Auto Sell) nao achado no jogo")
        if box.is_checked() != auto_sell:
            self._toggle(box)
            time.sleep(0.4)
            if box.is_checked() != auto_sell:
                raise RuntimeError("Auto Sell nao mudou")
            changed.append("Auto Sell " + ("ligado" if auto_sell else "desligado"))
        return changed

    def sell_all(self):
        """Rodape da Loot Pouch -> 'Vender tudo' (sem abrir janela). Drops de boss e Task ficam guardados pelo jogo."""
        button = self.page.locator(S.LOOT_SELL_ALL).first
        if button.count() == 0 or button.is_disabled():
            return False
        button.click()
        time.sleep(0.8)
        self._click_text(".modal", r"^(Vender|Confirmar|Vender tudo)$")   # se o jogo pedir confirmacao
        time.sleep(0.5)
        return True

    # ------------------------------------------------------------ tasks de produto
    def _open_tasks(self):
        self.close_windows()
        clicked = self.page.evaluate("s => { const e = document.querySelector(s); if (!e) return false; e.click(); return true; }", S.TASKS_OPEN)
        if not clicked:
            raise RuntimeError("botao de Tasks nao existe mais no jogo (seletor " + S.TASKS_OPEN + ")")
        if not self._wait(lambda: self.page.locator(S.TASKS_LIST).first.is_visible(), 6):
            raise RuntimeError("a janela de Tasks nao abriu")
        time.sleep(0.3)

    def read_tasks(self):
        """{'rows': {nome: done|active|locked|available}, 'active': [{name, have, need, ready, deliver}]}. Deixa a janela aberta."""
        self._open_tasks()
        data = self.page.evaluate(TASKS_JS)
        for task in data["active"]:
            task["ready"] = bool(task["deliver"] or (task["need"] and task["have"] >= task["need"]))
        return data

    def accept_task(self, name):
        row = self.page.locator(S.TASK_ROW).filter(has=self.page.locator(f"text={name}"))
        button = row.first.locator("button", has_text=S.TASK_ACCEPT_TEXT)
        if button.count() == 0 or button.first.is_disabled():
            raise RuntimeError(f"task '{name}' sem 'Aceitar' habilitado")
        button.first.click()
        if not self._wait(lambda: "accepted" in (row.first.get_attribute("class") or ""), 5):
            raise RuntimeError(f"task '{name}' nao ficou ativa")

    def deliver_task(self, name):
        """Botao da task ativa que NAO e' o Cancelar (texto ainda nao visto: Entregar/Concluir/Coletar)."""
        card = self.page.locator(S.TASK_ACTIVE).filter(has=self.page.locator(f"text={name}")).first
        button = card.locator("button:not(.tibia-task-cancel)").first
        if button.count() == 0 or button.is_disabled():
            raise RuntimeError(f"task '{name}' sem botao de entrega habilitado")
        text = button.inner_text().strip()
        if re.search(r"cancel|desist|abandon", text, re.I):
            raise RuntimeError(f"botao inesperado na task '{name}': {text}")
        button.click()
        time.sleep(0.8)
        self._click_text(".modal", r"^(Entregar|Confirmar|Concluir|Coletar|OK)$")
        if not self._wait(lambda: card.count() == 0 or not card.is_visible(), 6):
            raise RuntimeError(f"task '{name}' continua ativa depois de entregar")
        return text

    # ------------------------------------------------------------ bestiary
    def read_bestiary(self):
        """Cyclopedia > Bestiário: {criatura_minusculas: [abates, meta]} das conhecidas (as desconhecidas nem aparecem)."""
        from . import goals as goal_rules
        self.close_windows()
        self.page.evaluate("s => document.querySelector(s).click()", S.CYCLOPEDIA_OPEN)
        if not self._wait(lambda: self.page.locator(S.CYCLOPEDIA_TAB).first.is_visible(), 6):
            raise RuntimeError("a Cyclopedia nao abriu")
        try:
            self.page.locator(S.CYCLOPEDIA_TAB, has_text=S.BESTIARY_TAB_TEXT).first.click()
            if not self._wait(lambda: self.page.locator(S.BESTIARY_CLASS).first.is_visible(), 5):
                raise RuntimeError("aba Bestiário nao abriu")
            out = {}
            for title in self.page.evaluate(BESTIARY_JS):
                parsed = goal_rules.parse_bestiary_title(title)
                if parsed:
                    out[parsed[0].casefold()] = [parsed[1], parsed[2]]
            return out
        finally:
            self.close_windows()

    # ------------------------------------------------------------ prey
    def _open_prey(self):
        if self.page.locator(S.PREY_WINDOW).is_visible():
            return
        self.close_windows()
        self.page.evaluate("s => document.querySelector(s).click()", S.PREY_OPEN)
        if not self._wait(lambda: self.page.locator(S.PREY_WINDOW).is_visible(), 5):
            raise RuntimeError("a janela Prey nao abriu")

    def _select_slot(self, index):
        """Seleciona o espaco na lista da esquerda (o detalhe a direita mostra so o espaco selecionado)."""
        row = self.page.locator(S.PREY_WINDOW + " " + S.PREY_SLOT).nth(index)
        if "on" not in (row.get_attribute("class") or "").split():
            row.click()
        # o detalhe pode demorar pra trocar: so' le as criaturas quando ele mostra ESTE espaco ('Espaço N ...').
        # Lendo antes disso, o bot via as criaturas de outro espaco e rerolava sem achar a da caça (Cobra Vizier).
        want = f"Espaço {index + 1}"
        ok = self._wait(lambda: self.page.evaluate(
            "w => { const d = document.querySelector('.drk-prey-detail'); return !!d && d.innerText.startsWith(w); }", want), 4)
        if not ok:
            raise RuntimeError(f"detalhe da Prey nao trocou para o espaço {index + 1}")
        return row

    def read_prey(self, only=None):
        """Abre a Prey e devolve os espacos liberados: [{index, state, creature, bonus, time, options, reroll, reroll_enabled}].
        only=N: le so' o espaco N (ex.: depois de uma troca). Seleciona cada espaco para ler as criaturas e a troca dele."""
        self._open_prey()
        out = []
        indexes = [only] if only is not None else range(self.page.locator(S.PREY_WINDOW + " " + S.PREY_SLOT).count())
        for index in indexes:
            self._select_slot(index)
            slot = self.page.evaluate(PREY_SLOT_JS, [index, S.PREY_WINDOW + " " + S.PREY_SLOT, S.PREY_DETAIL,
                                                      S.PREY_CREATURE, S.PREY_REROLL_TITLE])
            if not slot or slot["state"] == "locked":
                continue
            slot["reroll"] = prey_rules.parse_reroll(slot.pop("reroll_title", ""), slot.pop("reroll_text", ""))
            out.append(slot)
        return out

    def _prey_options(self):
        return self.page.locator(S.PREY_DETAIL + " " + S.PREY_CREATURE).evaluate_all("l => l.map(b => b.title).join('|')")

    def prey_choose(self, index, creature):
        row = self._select_slot(index)
        self.page.locator(S.PREY_DETAIL + " " + S.PREY_CREATURE + f'[title="{creature}"]').first.click()
        time.sleep(0.4)
        confirm = self.page.locator(S.PREY_CONFIRM).first
        if confirm.count() == 0 or not confirm.is_enabled():
            raise RuntimeError(f"Confirmar da Prey desabilitado ({creature})")
        confirm.click()
        if not self._wait(lambda: S.PREY_SELECT_TEXT not in (row.inner_text() or ""), 6):
            raise RuntimeError(f"Prey {creature} nao ficou ativa")

    def prey_reroll(self, index, max_price=0):
        """Troca a lista do espaco (botao 'Trocar a lista' do detalhe). Se o jogo pedir confirmacao com preco, so' paga
        se o preco for <= max_price; senao cancela. NUNCA 'Escolher entre todas' (gasta cartas)."""
        self._select_slot(index)
        before = self._prey_options()
        tool = self.page.locator(S.PREY_DETAIL + f" .drk-prey-btn[title^='{S.PREY_REROLL_TITLE}']").first
        if tool.count() == 0 or tool.is_disabled():
            raise RuntimeError("Trocar a lista da Prey desabilitado")
        tool.click()
        time.sleep(0.6)
        ask = self.page.locator(S.PREY_ASK)
        if ask.count() and ask.first.is_visible():
            price = prey_rules.parse_price(ask.first.inner_text()) or 0
            if price > max_price:
                self.page.locator(S.PREY_ASK_CANCEL).first.click()
                raise RuntimeError(f"troca da lista custa {price} de ouro (limite {max_price}): cancelado")
            self.page.locator(S.PREY_ASK_PAY).first.click()
        if not self._wait(lambda: self._prey_options() != before, 6):
            raise RuntimeError("a lista da Prey nao mudou")

    # ------------------------------------------------------------ auto boss
    def _bosses_open(self):
        return self.page.locator("button.bs-go").first.is_visible() if self.page.locator("button.bs-go").count() else False

    def _open_bosses_window(self):
        if self._bosses_open():
            return
        self.close_windows()
        # menu principal (botao 'Abrir menu principal') > aba 'Aventura' > 'Bosses (Chefes e Auto Boss)'
        self.page.evaluate("""() => { const b = document.querySelector('button[aria-label="Abrir menu principal"]')
            || [...document.querySelectorAll('button')].find(x => x.offsetParent && x.innerText.trim() === 'Menu'); if (b) b.click(); }""")
        try:
            aventura = self.page.locator(".mm-tab", has_text="Aventura").first
            if not self._wait(aventura.is_visible, 5):
                raise RuntimeError("menu principal nao abriu")
            aventura.click()
            clicked = lambda: self.page.evaluate(BOSSES_ITEM_JS)
            if not self._wait(clicked, 4):
                raise RuntimeError("aba Aventura sem 'Bosses'")
            if not self._wait(self._bosses_open, 6):
                raise RuntimeError("janela Bosses nao abriu")
        except Exception:
            self._close_menu()
            raise

    def _close_menu(self):
        """Fecha o menu principal (se estiver aberto) para nao deixar a tela travada."""
        self.page.evaluate("""() => { const b = document.querySelector('button[aria-label="Fechar menu"]');
            if (b && b.offsetParent) b.click(); }""")
        self._wait(lambda: not self.page.locator(".mm-tab", has_text="Aventura").first.is_visible(), 2)

    def _boss_rows(self):
        """[(boss, status)] da janela Bosses ('Em cooldown' = ja feito/indisponivel; o resto = na fila/pronto)."""
        text = self.page.evaluate(BOSS_TEXT_JS) or ""
        return re.findall(r"^\d+\n([^\n]+)\n([^\n]+)\n×", text, re.M)

    def start_auto_boss(self):
        """Menu > Aventura > Bosses > 'Iniciar Auto Boss'. Devolve (status, ultimo_boss): status 'iniciado' ou
        'sem bosses prontos' (todos em cooldown); ultimo_boss = o ultimo da fila (acompanhado pra saber quando termina).
        O jogo devolve a Party pra caça sozinho quando a fila termina."""
        self._open_bosses_window()
        ready = [name for name, status in self._boss_rows() if "cooldown" not in status.lower()]
        go = self.page.locator("button.bs-go").first
        if go.is_disabled():
            result = "sem bosses prontos"
        else:
            go.click()
            time.sleep(1.0)
            result = "iniciado"
        self.close_windows()
        return result, (ready[-1] if result == "iniciado" and ready else None)

    def boss_remaining(self, boss):
        """(ainda na fila?, quantos bosses prontos faltam). Usado pelo progresso e pelo alerta de fila parada."""
        self._open_bosses_window()
        rows = self._boss_rows()
        status = dict(rows).get(boss)
        remaining = sum(1 for _, s in rows if "cooldown" not in s.lower())
        self.close_windows()
        return (status is not None and "cooldown" not in status.lower()), remaining

    def boss_pending(self, boss):
        """True enquanto o boss ainda esta pronto/na fila (nao foi feito). False = o ultimo da fila terminou."""
        self._open_bosses_window()
        status = dict(self._boss_rows()).get(boss)
        self.close_windows()
        return status is not None and "cooldown" not in status.lower()

    # ------------------------------------------------------------ warzone diaria
    def warzone_start(self):
        """Menu > Aventura > Quests > 'Warzone I · II · III' > 'Entrar na arena'. Devolve 'iniciada', 'ja feita' ou
        'indisponivel (...)'. A Party vai junto (quem esta na cidade/house entra com o lider)."""
        self.close_windows()
        self.page.evaluate("""() => { const b = document.querySelector('button[aria-label="Abrir menu principal"]')
            || [...document.querySelectorAll('button')].find(x => x.offsetParent && x.innerText.trim() === 'Menu'); if (b) b.click(); }""")
        try:
            aventura = self.page.locator(".mm-tab", has_text="Aventura").first
            if not self._wait(aventura.is_visible, 5):
                raise RuntimeError("menu principal nao abriu")
            aventura.click()
            if not self._wait(lambda: self.page.evaluate(QUESTS_ITEM_JS), 4):
                raise RuntimeError("aba Aventura sem 'Quests'")
            # a janela lembra o filtro (ex.: 'Para fazer'): sempre volta pra 'Todas' pra ver a Warzone
            self._wait(lambda: self.page.evaluate(QUESTS_ALL_TAB_JS), 3)
            # a lista pagina (Warzone pode ficar na pagina 2): busca 'Warzone' no campo de busca
            search = self.page.locator('input[placeholder^="Buscar quest"]').first
            if search.count() and search.is_visible():
                search.fill("Warzone")
                time.sleep(0.6)
            if not self._wait(lambda: self.page.locator(".qw-row", has_text="Warzone").count() > 0, 6):
                raise RuntimeError("janela Quests nao abriu")
        except Exception:
            self._close_menu()
            raise
        try:
            self.page.locator(".qw-row", has_text="Warzone").first.click()
            if not self._wait(lambda: self.page.evaluate(WARZONE_DETAIL_JS) is not None, 4):
                raise RuntimeError("detalhe da Warzone nao abriu")
            info = self.page.evaluate(WARZONE_DETAIL_JS)
            if info["opened"] is not None and info["total"] and info["opened"] >= info["total"]:
                return "ja feita"
            if info["label"] != "Entrar na arena" or info["disabled"]:
                return f"indisponivel ({info['label'] or 'sem botao'}; fora de combate: {info['fora']})"
            self.page.locator(".qw-detail button", has_text="Entrar na arena").first.click()
            time.sleep(2.0)
            return "iniciada"
        finally:
            self.close_windows()

    def warzone_running(self):
        """True enquanto a Warzone roda na tela (o bot espera; ela sai sozinha e a Party volta pra cidade)."""
        return bool(self.page.evaluate(WARZONE_RUNNING_JS))

    # ------------------------------------------------------------ login
    def login(self, username, password):
        """Pagina inicial -> 'Entrar' -> usuario/senha -> 'Entrar no jogo'. A senha nunca vai pro log."""
        if not self.page.locator(S.LOGIN_PASSWORD).first.is_visible():
            self._click_text("body", S.LOGIN_OPEN_TEXT)
            if not self._wait(lambda: self.page.locator(S.LOGIN_PASSWORD).first.is_visible(), 6):
                raise RuntimeError("formulario de login nao apareceu")
        pwd = self.page.locator(S.LOGIN_PASSWORD + ":visible").first
        user = self.page.locator(S.LOGIN_USER + ":visible").first
        if user.count() == 0:
            user = self.page.locator("input[type=text]:visible").first
        user.fill(username)
        pwd.fill(password)
        if not self._click_text("body", S.LOGIN_SUBMIT_TEXT):
            pwd.press("Enter")
        visible = """s => [...document.querySelectorAll(s)].some(e => e.getBoundingClientRect().width > 0)"""
        if not self._wait(lambda: self.page.evaluate(visible, S.GAME_VISIBLE), 30):
            raise RuntimeError("login nao entrou no jogo")
