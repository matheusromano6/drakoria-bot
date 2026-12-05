"""Configuracao do bot (config.json ao lado do .exe). O que nao estiver no arquivo usa o padrao daqui."""
import copy
import json
import os

DIFFICULTIES = ["Fácil", "Normal", "Difícil", "Insano", "Pesadelo", "Inferno", "Impossível"]

DEFAULTS = {
    "cdp_url": "http://127.0.0.1:9224",
    # abre o IdleDeck com a depuracao se a porta estiver fechada; desligar quando o jogo roda em outro navegador
    # (Brave/Opera abertos com --remote-debugging-port, ex.: Opera GX com VPN na porta 9223)
    "launch_idledeck": True,
    "browser": None,                      # {name, path}: navegador aberto pelo bot (aba Login) - reaberto se fechar   # IdleDeck com depuracao remota (mesma porta dos outros bots)
    "poll_seconds": 5,                    # 1 leitura (1 evaluate) a cada N segundos
    "hunt": "",                           # caça padrao (escolhida pelo usuario); vazio = sem caça padrao -> treina
    # stamina de caça (max 42h; abaixo de 14h a XP cai pela metade): treina abaixo de train_below ate resume
    "stamina": {"enabled": True, "train_below_hours": 14, "resume_hours": 24},
    # auto boss: 1x por dia no horario (Menu > Aventura > Bosses > Iniciar Auto Boss). Acompanha o ultimo boss da fila;
    # max_hours = rede de seguranca se o ultimo nunca terminar
    "boss": {"enabled": True, "time": "00:01", "max_hours": 4},
    # Warzone diaria (Quests > Warzone I-II-III): 1x por dia por conta, depois do boss. max_minutes = rede de seguranca
    "warzone": {"enabled": True, "max_minutes": 30},
    "difficulty": "Normal",               # Insano+ pede level (250/450/700/1000)
    "act": "Ato I",                       # "Ato I" | "Ato II": aba da janela de caça (cada ato tem suas dificuldades)
    "loot": {
        "auto_sell": "on",                # "on" = Auto Sell ligado (botao do rodape da Loot Pouch) | "off" | "auto" = liga se Premium
        "sell_at_items": 30,              # sem Auto Sell: 'Vender tudo agora' com a Loot Pouch nesse numero de itens
        "check_minutes": 30,              # confere o Auto Sell (rodape da Loot Pouch)
    },
    # Prey: espaco livre -> criatura da caça (a que mais aparece); senao troca gratis; depois troca paga com OURO
    # ("until_found" = ate achar | "budget" = ate gold_per_day por dia); nao achou -> qualquer uma (tenta de novo em 2h).
    # Nunca gasta cartas (Prey Wildcards) nem Drako Coins.
    "prey": {
        "enabled": True,
        "mode": "budget",
        "gold_per_day": 5000,
        "reserve_gold": 0,                # nunca deixa o ouro abaixo disso trocando lista
        "check_minutes": 10,
        "max_rerolls_per_check": 10,
    },
    # objetivos (aba Objetivos): filas escolhidas pelo usuario. Caça: task ativa -> bestiary -> caça da aba Regras
    "goals": {
        "enabled": True,                  # confere as tasks (tambem as aceitas na mao) e segue a fila
        "tasks": [],                      # nomes das tasks de produto, na ordem
        "bestiary": [],                   # criaturas, na ordem
        "check_minutes": 10,
        "difficulty": {},                 # task/criatura -> dificuldade (vazio = a da aba Regras)
        "bestiary_minutes": 30,           # rele os abates na Cyclopedia (o rastreador some com task ativa)
    },
    # Marketplace (aba Market): observa categorias, guarda historico (market.db), alerta e compra com permissao
    "market": {
        "enabled": True,
        "interval_minutes": 2,             # varredura completa (reserva; o ao vivo reage na hora)
        "live": True,                      # escuta os eventos do mercado e reage em ~1-2 s
        "categories": ["Imbuement Materials"],
        "good": 0.15, "great": 0.25, "excellent": 0.40,   # desconto vs preço justo: boa / muito boa / excelente
        "trend_down": 0.10,                # preço caindo mais que isso derruba um nivel
        "alert_min_quality": "boa",
        "alerts_watched_only": False,      # True = so' alerta itens marcados como observados
        "auto_buy": False,                 # chave GERAL da compra automatica (desligada por padrao)
        "daily_budget": 200000,            # ouro maximo gasto pelo bot por dia
        "reserve_gold": 1000000,           # nunca deixa o ouro abaixo disso
        "claim": True,
        "warmup_seconds": 60,              # ao ligar o bot: so' le o mercado nesse tempo, sem comprar                     # resgata a compra da Caixa do Mercado pro Banco
        "rules": {},                       # nome (minusculas) -> {watch, buy, max_price, quantity}
        # imbuements observados: id -> {watch, buy, pay_pct (% da referencia), stock (aplicações em estoque, padrao 2)}
        "imbuements": {},
    },
    # imbuements (aba Imbuements): metas por personagem/equipamento. O bot aplica/reaplica quando acaba e junta os
    # materiais (Market e/ou caça) quando falta menos de prepare_hours. Prioridade acima de tasks/bestiary.
    "imbuing": {
        "enabled": True,
        "targets": [],                     # [{member, slot, imbuement, tier 0..2, source auto|hunt|market}]
        "prepare_hours": 6,
        "end": "default",                  # tudo pronto: "default" (caça padrão/treino) | "loop" (continua juntando)
        "difficulty": "",                  # vazia = a da aba Regras
        "buy_pct": 100,                    # 'Automático' compra so' ate X% do preço justo (senao caça)
        "daily_budget": 3000000,           # ouro por dia em compras de material de imbuement
        "check_minutes": 2,
    },
    # Builder (Escolher Hunt > Builder): ao iniciar a caca aplica no Helper as magias e curas que o jogo sugere pra cada personagem
    "builder": {"enabled": True},
    # Atlas Celestial: a cada check_minutes confere os pontos livres de todos os personagens e aplica a build
    # (Vocacao -> caminhos A/B/C/L1/L2). reserve_gold = ouro que nunca e' gasto nos pontos pagos.
    "atlas": {"enabled": True, "check_minutes": 30, "auto_apply": True},
    # gold que o bot NUNCA gasta nas compras automaticas (Atlas e arma de exercicio). Editavel na aba Regras.
    "gold_reserve": 5000000,
    # compra de arma de exercicio (Loja > Treinamento) 1x por dia por conta, na cidade antes do treino.
    # target_stamina_h = stamina que o bot quer ao treinar (a compra e' o que falta, descontando a mochila);
    # max_buy = maximo comprado de uma vez
    "exercise": {"enabled": False, "target_stamina_h": 40, "max_buy": 10, "simulate": False, "recheck_minutes": 120},
    "user_idle_seconds": 60,              # janela do usuario aberta: o bot espera isso depois que ela fechar
    "relogin": True,                      # entra sozinho com o login salvo (aba Login) se o jogo deslogar
    "error_reload_seconds": 60,           # pagina de erro/desconectado: recarrega a cada N s
    "unknown_reload_seconds": 120,        # estado desconhecido por mais disso: recarrega
    "cooldown_fail_seconds": 300,         # acao que falhou espera isso antes de tentar de novo
    "bosses": [],                         # (futuro) fila de bosses
}


def _merge(base, extra):
    out = copy.deepcopy(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load(path):
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    else:
        save(path, DEFAULTS)
    return _merge(DEFAULTS, data)


def save(path, config):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(config, file, ensure_ascii=False, indent=2)


# Perfis de regras: um conjunto salvo (ex.: 'farm', 'boss', 'treino') que pode ser aplicado de uma vez.
PROFILE_KEYS = ["hunt", "act", "exercise", "atlas", "stamina", "boss", "gold_reserve", "builder"]


def save_profile(cfg, name):
    """Guarda as regras atuais (PROFILE_KEYS) como perfil 'name' dentro de cfg['profiles']."""
    cfg.setdefault("profiles", {})[name] = {k: copy.deepcopy(cfg[k]) for k in PROFILE_KEYS if k in cfg}
    return cfg


def load_profile(cfg, name):
    """Aplica o perfil 'name' nas regras. Devolve False se ele nao existe."""
    profile = (cfg.get("profiles") or {}).get(name)
    if profile is None:
        return False
    for key, value in profile.items():
        if key in PROFILE_KEYS:
            cfg[key] = copy.deepcopy(value)
    return True
