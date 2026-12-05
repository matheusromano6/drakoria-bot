"""TODOS os seletores/textos do Drakoria (mapeados ao vivo em 16/10/2026, build 2030-online416).
O jogo muda textos com atualizacoes: preferir classes estaveis e regex com variantes."""

GAME_HOST = "drakoriaidle.com.br"

# cena central: a classe diz o estado
SCENE = "main.content > section"
SCENE_HUNTING = "spatial-battle-stage"          # caçando
SCENE_HOUSE = "house-scene"                     # na house (treino no dummy)
SCENE_CITY = "city-temple-scene"                # Thais / parado

# menu (itens escondidos por aba: clicar via JS)
NAV = "button.nav-item[data-nav='{}']"          # hunt, bosses, party, city, inventory...

# cidade
CITY_GO = "button.cp-btn-go"                    # "Caçar em <hunt>"
CITY_DEST = ".cp-dest"                          # title "Próximo destino: X · Mundo · Level N+"

# escolher hunt
PICKER = "section.hunt-picker-window"
PICKER_CLOSE = "[aria-label='Fechar a escolha de hunt']"
PICKER_SEARCH = "input[aria-label^='Buscar hunt']"
PICKER_BAND_ALL = ".hw-band"                    # 1o = Todas
PICKER_TILE = ".hw-tile"
PICKER_TILE_MAIN = "button.hw-tile-main"
PICKER_BEST = ".hw-fit.fit-best"                # "Melhor escolha" do jogo pro level da party
PICKER_START = "button.hw-start:not(.hw-start-offline)"   # "Caçada online"

# preparar caçada (dificuldade)
DIFF_WINDOW = ".hcd-window"
DIFF_OPTION = ".hcd-option"                     # texto comeca com o nome (Fácil/Normal/Difícil/Insano...)
DIFF_CONFIRM = ".hcd-confirm"                   # "Entrar na caçada"

# caçando
HUNT_EXIT = "button.cp-btn.danger"              # title "Retornar para Thais"
HUNT_TRACKER_ROW = ".bestiary-tracker-row"      # title "Troll: 4 de 250 kills · faltam 246..."
HUNT_DIFFICULTY = ".world-hunt-difficulty-control"
HUNT_DETAILS = "button.cp-btn[title='Detalhes das criaturas']"   # abre .creature-window.is-hunt com o NOME da caça
HUNT_DETAILS_WINDOW = ".creature-window.is-hunt"

# stamina (painel de skills): '.td-skill.resource-meter' texto 'Stamina 23:07:40', title 'Stamina da Caçada (maximo 42:00)...'
STAMINA = ".td-skill.resource-meter"
# ir treinar: o item de menu 'Treino Online' leva da cidade direto pra house JA treinando (validado 20/10)
TRAIN_ONLINE = ".training-online-menu-item"

# house / treino
HOUSE_STOP = ".house-hud-btn.danger"            # "Parar" (title "Parar treino"); parado vira "Treinar" (.primary)
HOUSE_LEAVE = "button[title='Sair da house']"    # parado na house -> Thais

# loot pouch (v1.18: rodape fixo na pagina do jogo; nao precisa abrir a janela)
LOOT_DOCK = "#lootPouchDockFooter"              # 'Auto Sell' + 'em 0:05' + 'Vender tudo'
LOOT_AUTOSELL_INPUT = "input[data-setting='loot-auto-sell']"
LOOT_SELL_ALL = ".lp-dock-sellall"              # 'Vender tudo' (data-action loot-sell-all)
# drops de boss e itens de Task ficam guardados sozinhos (sem checkbox de protecao)

# janelas que aparecem sozinhas
OFFLINE_REPORT = ".op-window"                   # "Sua Party continuou treinando"
OFFLINE_COLLECT = ".op-collect"                 # "Coletar e continuar"
# botoes "inofensivos" pra fechar avisos/relatorios/morte
DISMISS_TEXT = r"^(Coletar e continuar|Continuar|OK|Ok|Fechar|Entendi|Confirmar)$"

# tasks de produto (Cyclopedia > Tasks). Ate 2 ativas; aceitar/entregar sem confirmacao (entregar: ainda nao visto)
TASKS_OPEN = ".quick-access-button[title^='Tasks']"
TASKS_LIST = ".tibia-tasks-list"
TASK_ROW = ".tibia-tasks-list .tibia-task-row"   # classes: claimed / accepted / locked
TASK_ACCEPT_TEXT = "Aceitar"
TASK_ACTIVE = ".tibia-tasks-active .tibia-task-active"

# cyclopedia / bestiary
CYCLOPEDIA_OPEN = ".quick-access-button[title^='Cyclopedia']"
CYCLOPEDIA_TAB = ".cyclopedia-tab"
BESTIARY_TAB_TEXT = "Bestiário"
BESTIARY_CLASS = ".bestiary-class-tile"          # 'Vermes 3 / 74' (conhecidas / total)

# prey (v1.18, janela mestre-detalhe: lista de espacos a esquerda, detalhe do espaco selecionado a direita).
# Espacos 1-2 liberados; 3 e 4 = Drako Shop. NUNCA: Comprar cartas / Escolher entre todas (gastam cartas).
PREY_OPEN = ".drk-prey-topbar"
PREY_WINDOW = ".drk-prey-window"
PREY_SLOT = ".drk-prey-row"                     # data-slot=N; texto 'Escolha sua presa' / 'trancado' / outro = ativa
PREY_DETAIL = ".drk-prey-detail"                # painel do espaco selecionado (state-selection / ...)
PREY_CREATURE = ".drk-prey-cr"                  # title = criatura (dentro do detalhe)
PREY_CONFIRM = ".drk-prey-detail .drk-prey-btn.green[title^='Confirmar']"
PREY_REROLL_TITLE = "Trocar a lista"            # botao 'Trocar lista 175k gold' (title traz o preco)
PREY_SELECT_TEXT = "Escolha sua presa"          # espaco liberado e ainda sem criatura
PREY_LOCKED_TEXT = "trancado"
PREY_ASK = ".drk-prey-ask"                      # confirmacao 'Trocar a lista do espaço N por X gold?' (ainda nao visto em 1.18)
PREY_ASK_PAY = ".drk-prey-ask button.green"     # 'Pagar 3.000 gold'
PREY_ASK_CANCEL = ".drk-prey-ask button:not(.green)"   # 'Cancelar'

# login (pagina inicial do site)
LOGIN_OPEN_TEXT = r"^(Entrar|Já tenho conta)$"
LOGIN_SUBMIT_TEXT = r"Entrar no jogo"
LOGIN_PASSWORD = "input[type=password]"
LOGIN_USER = "input[name=username]"               # 'Seu usuário' (o form fica escondido ate clicar 'Entrar')
# a interface do jogo EXISTE (escondida) atras da pagina inicial: 'logado' = elemento do jogo VISIVEL (20/10)
GAME_VISIBLE = ".td-member, .topbar-gold-balance"

# nunca clicar
NEVER = [".online-logout-top-button", ".training-offline-menu-item", ".logout-menu-item", "[data-nav='gm']"]

WINDOW_CLOSE = (".tibia-window-controls button, .tibia-window button[title='Fechar'], "
                ".workspace-window button[title='Fechar'], .workspace-window [aria-label='Fechar']")
