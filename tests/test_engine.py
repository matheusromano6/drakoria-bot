import copy
import datetime
import unittest

from drakoria_bot import config
from drakoria_bot.account import Member, State
from drakoria_bot.engine import Engine

HUNTS = [{"name": "Troll Cave", "level": 5, "creatures": ["Troll", "Young Troll", "Rat", "Spider"]},
         {"name": "Rotworms", "level": 15, "creatures": ["Carrion Worm", "Rotworm"]}]
TROLLS = ["Troll", "Young Troll", "Rat", "Spider"]


class FakeAccount:
    """Simula a pagina do jogo: o estado so muda quando o bot 'clica'."""

    def __init__(self, phase="city", premium=True, loot=0, tracker=None):
        self.st = State(phase=phase, premium=premium, loot_items=loot, tracker=tracker or [],
                        members=[Member("Alfa", "TANK", 8), Member("Beta", "DPS", 8)])
        self.calls = []
        self.best = "Troll Cave"
        self.fail = set()
        self.prey = []          # espacos da Prey
        self.prey_lists = []    # proximas listas ao trocar
        self.closed = 0
        self.task_rows = {}     # nome -> done|active|locked|available
        self.task_active = []   # [{name, have, need, deliver}]

    def read(self):
        return copy.deepcopy(self.st)

    def _call(self, name, *args):
        self.calls.append((name,) + args)
        if name in self.fail:
            raise RuntimeError("falhou")

    def reload(self):
        self._call("reload")

    def dismiss_popups(self):
        self._call("dismiss")
        if getattr(self, "user_window", False):
            return None                                   # janela do usuario: o bot nao fecha
        self.st.modals = []
        return "relatório offline coletado"

    def loot_settings(self, auto_sell):
        self._call("loot_settings", auto_sell)
        return []

    def sell_all(self):
        self._call("sell_all")
        self.st.loot_items = 0
        return True

    def best_hunt(self):
        self._call("best_hunt")
        return self.best

    def start_hunt(self, hunt, difficulty, act=None):
        self._call("start_hunt", hunt, difficulty)
        self.st.phase = "hunting"
        self.st.difficulty = difficulty
        self.st.tracker = list(next((h["creatures"] for h in HUNTS if h["name"] == hunt), []))

    def change_difficulty(self, diff, act=None):
        self._call("change_difficulty", diff)
        self.st.difficulty = diff
        return True

    def start_auto_boss(self):
        self._call("start_auto_boss")
        return getattr(self, "boss_result", ("sem bosses prontos", None))

    def boss_pending(self, boss):
        self._call("boss_pending", boss)
        return getattr(self, "boss_still", False)

    def boss_remaining(self, boss):
        self._call("boss_pending", boss)            # mesma chamada: a checagem da fila
        return getattr(self, "boss_still", False), 1 if getattr(self, "boss_still", False) else 0

    def read_bestiary(self):
        self._call("read_bestiary")
        return dict(getattr(self, "bestiary", {}))

    def read_hunt_catalog(self):
        return []                                   # sem catalogo: o engine segue com a lista de teste

    def current_hunt(self):
        self._call("current_hunt")
        return getattr(self, "hunt_name", None) or "Troll Cave"

    def start_training(self):
        self._call("start_training")
        self.st.phase = "house"

    def leave_hunt(self):
        self._call("leave_hunt")
        self.st.phase = "city"

    def stop_training(self):
        self._call("stop_training")
        self.st.phase = "house_idle"

    def leave_house(self):
        self._call("leave_house")
        self.st.phase = "city"

    def read_prey(self, only=None):
        self._call("read_prey")
        data = copy.deepcopy(self.prey)
        return [s for s in data if s["index"] == only] if only is not None else data

    def prey_choose(self, index, creature):
        self._call("prey_choose", index, creature)
        slot = self.prey[index]
        slot.update(state="active", creature=creature, options=[])

    def prey_reroll(self, index, max_price=0):
        self._call("prey_reroll", index)
        slot = self.prey[index]
        slot["options"] = self.prey_lists.pop(0)
        slot["reroll"] = {"free": False, "gold": 300, "cards": False}

    def read_tasks(self):
        self._call("read_tasks")
        active = [dict(a, ready=a.get("deliver", False)) for a in self.task_active]
        return {"rows": dict(self.task_rows), "active": copy.deepcopy(active)}

    def accept_task(self, name):
        self._call("accept_task", name)
        self.task_rows[name] = "active"
        self.task_active.append({"name": name, "have": 0, "need": 100, "deliver": False})

    def deliver_task(self, name):
        self._call("deliver_task", name)
        self.task_rows[name] = "done"
        self.task_active = [a for a in self.task_active if a["name"] != name]
        return "Entregar"

    def close_windows(self):
        self.closed += 1

    def login(self, user, password):
        self._call("login", user)
        self.st.phase = "city"


class FakeCreds:
    def __init__(self, users):
        self.users = users

    def usernames(self):
        return list(self.users)

    def get(self, user):
        return "segredo"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(acc, creds=None, **cfg_over):
    cfg_over.setdefault("prey", {"enabled": False})
    cfg_over.setdefault("goals", {"enabled": False})
    cfg_over.setdefault("imbuing", {"enabled": False})
    cfg_over.setdefault("boss", {"enabled": False})  # auto boss tem teste proprio (horario 00:01)
    cfg_over.setdefault("warzone", {"enabled": False})  # warzone tem teste proprio
    cfg = config._merge(config.DEFAULTS, cfg_over)
    clock = Clock()
    logs = []
    eng = Engine([acc], cfg, logs.append, credentials=creds, clock=clock)
    eng.hunts = HUNTS
    return eng, clock, logs


def names(acc):
    return [c[0] for c in acc.calls]


class EngineTest(unittest.TestCase):
    def test_first_tick_checks_loot_then_hunts_chosen(self):
        acc = FakeAccount()
        eng, clock, _ = make(acc, hunt="Troll Cave")
        eng.tick(acc)
        self.assertEqual(acc.calls, [("loot_settings", True)])     # premium -> Auto Sell ligado + protecao
        eng.tick(acc)
        self.assertEqual(acc.calls[-1], ("start_hunt", "Troll Cave", "Normal"))
        self.assertNotIn("best_hunt", names(acc))
        eng.tick(acc)                                                # caçando a certa: nada
        self.assertEqual(len(acc.calls), 2)

    def test_no_hunt_chosen_goes_training_never_idle(self):
        acc = FakeAccount(phase="city")
        eng, clock, logs = make(acc)
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "start_training")
        eng.tick(acc)                                                # treinando: fica
        self.assertEqual(names(acc).count("start_training"), 1)

    def test_low_stamina_leaves_hunt_trains_and_returns(self):
        acc = FakeAccount(phase="hunting", tracker=TROLLS)
        acc.st.stamina = 13.5
        eng, clock, logs = make(acc, hunt="Troll Cave")
        eng.tick(acc)       # loot
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "leave_hunt")
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "start_training")
        acc.st.stamina = 20                                          # ainda abaixo de 24: continua treinando
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "start_training")
        acc.st.stamina = 24.5
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "stop_training")
        self.assertTrue(any("stamina recuperada" in line for line in logs))

    def test_free_account_sells_at_threshold(self):
        acc = FakeAccount(phase="hunting", premium=False, loot=5, tracker=TROLLS)
        eng, clock, _ = make(acc, hunt="Troll Cave", loot={"sell_at_items": 10, "auto_sell": "auto"})
        eng.tick(acc)
        self.assertEqual(acc.calls[0], ("loot_settings", False))
        eng.tick(acc)
        self.assertNotIn("sell_all", names(acc))
        acc.st.loot_items = 10
        eng.tick(acc)
        self.assertIn("sell_all", names(acc))
        self.assertEqual(acc.st.loot_items, 0)

    def test_premium_never_sells_by_bot(self):
        acc = FakeAccount(phase="hunting", loot=500, tracker=TROLLS)
        eng, clock, _ = make(acc, hunt="Troll Cave")
        for _ in range(3):
            eng.tick(acc)
        self.assertNotIn("sell_all", names(acc))

    def test_auto_sell_choice_overrides_premium(self):
        acc = FakeAccount(phase="hunting", premium=True, tracker=TROLLS)
        eng, clock, _ = make(acc, loot={"auto_sell": "off"})
        eng.tick(acc)
        self.assertEqual(acc.calls[0], ("loot_settings", False))

    def test_loot_settings_rechecked_periodically(self):
        acc = FakeAccount(phase="hunting", tracker=TROLLS)
        eng, clock, _ = make(acc, hunt="Troll Cave")
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc).count("loot_settings"), 1)
        clock.t += 31 * 60
        eng.tick(acc)
        self.assertEqual(names(acc).count("loot_settings"), 2)

    def test_fixed_hunt_and_switch_after_two_reads(self):
        acc = FakeAccount(phase="hunting", tracker=TROLLS)
        eng, clock, _ = make(acc, hunt="Rotworms", difficulty="Difícil")
        eng.tick(acc)       # loot
        eng.tick(acc)       # 1a leitura diferente
        self.assertNotIn("start_hunt", names(acc))
        eng.tick(acc)
        self.assertEqual(acc.calls[-1], ("start_hunt", "Rotworms", "Difícil"))
        self.assertNotIn("best_hunt", names(acc))

    def test_house_training_is_stopped_in_hunt_mode(self):
        acc = FakeAccount(phase="house")
        eng, clock, _ = make(acc, hunt="Troll Cave")
        eng.tick(acc)
        eng.tick(acc)
        self.assertIn("stop_training", names(acc))
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "leave_house")
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "start_hunt")

    def test_old_watch_mode_is_ignored_never_idle(self):
        acc = FakeAccount(phase="house_idle")
        eng, clock, _ = make(acc, mode="watch")          # config antiga 'Só vigiar': agora sempre caça ou treina
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc)[-1], "start_training")

    def test_relogin_with_saved_login(self):
        acc = FakeAccount(phase="login")
        eng, clock, logs = make(acc, FakeCreds(["conta1"]))
        eng.tick(acc)
        self.assertEqual(acc.calls, [("login", "conta1")])
        self.assertFalse(any("segredo" in line for line in logs))

    def test_relogin_without_login_only_warns(self):
        acc = FakeAccount(phase="login")
        eng, clock, logs = make(acc, FakeCreds([]))
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(acc.calls, [])
        self.assertEqual(sum("nenhum login" in line for line in logs), 1)

    def test_relogin_disabled(self):
        acc = FakeAccount(phase="login")
        eng, clock, _ = make(acc, FakeCreds(["conta1"]), relogin=False)
        eng.tick(acc)
        self.assertEqual(acc.calls, [])

    def test_error_reloads_with_interval(self):
        acc = FakeAccount(phase="error")
        eng, clock, _ = make(acc)
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc), ["reload"])
        clock.t += 61
        eng.tick(acc)
        self.assertEqual(names(acc), ["reload", "reload"])

    def test_unknown_reloads_only_after_timeout(self):
        acc = FakeAccount(phase="unknown")
        eng, clock, _ = make(acc)
        eng.tick(acc)
        clock.t += 60
        eng.tick(acc)
        self.assertEqual(acc.calls, [])
        clock.t += 70
        eng.tick(acc)
        self.assertEqual(names(acc), ["reload"])

    def test_popup_dismissed_first(self):
        acc = FakeAccount()
        acc.st.modals = ["Sua Party continuou treinando"]
        eng, clock, _ = make(acc)
        eng.tick(acc)
        self.assertEqual(names(acc), ["dismiss"])

    def test_failed_action_waits_cooldown(self):
        acc = FakeAccount()
        acc.fail.add("start_hunt")
        eng, clock, logs = make(acc, hunt="Troll Cave")
        eng.tick(acc)       # loot
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc).count("start_hunt"), 1)
        clock.t += 301
        eng.tick(acc)
        self.assertEqual(names(acc).count("start_hunt"), 2)


def prey_slot(options, free=True):
    return {"index": 0, "state": "selection", "creature": "", "bonus": "", "time": "", "options": options,
            "reroll_enabled": True, "reroll": {"free": free, "gold": None, "cards": False}}


class PreyEngineTest(unittest.TestCase):
    def setUp(self):
        self.acc = FakeAccount(phase="hunting", tracker=TROLLS)
        self.acc.st.kills = {"Troll": 40, "Rat": 3}
        self.acc.st.gold = "4,9k"

    def run_prey(self, **prey):
        conf = {"enabled": True, "mode": "budget", "gold_per_day": 1000}
        conf.update(prey)
        eng, clock, logs = make(self.acc, hunt="Troll Cave", prey=conf)
        eng.tick(self.acc)      # loot
        eng.tick(self.acc)      # prey
        return eng, clock, logs

    def test_picks_most_seen_creature_of_hunt(self):
        self.acc.prey = [prey_slot(["Bat", "Rat", "Troll"])]
        self.run_prey()
        self.assertIn(("prey_choose", 0, "Troll"), self.acc.calls)
        self.assertNotIn("prey_reroll", names(self.acc))
        self.assertGreaterEqual(self.acc.closed, 1)

    def test_free_then_paid_reroll_until_found(self):
        self.acc.prey = [prey_slot(["Bat"])]
        self.acc.prey_lists = [["Wolf"], ["Spider", "Orc"]]
        eng, clock, logs = self.run_prey()
        self.assertEqual(names(self.acc).count("prey_reroll"), 2)    # gratis + 1 paga (300)
        self.assertIn(("prey_choose", 0, "Spider"), self.acc.calls)
        self.assertEqual(eng._spent_today()[1], 300)

    def test_budget_exhausted_waits_not_any(self):
        self.acc.prey = [prey_slot(["Bat"], free=False)]
        self.acc.prey[0]["reroll"]["gold"] = 2000
        self.run_prey()
        self.assertNotIn("prey_reroll", names(self.acc))
        self.assertFalse(any(c[0] == "prey_choose" for c in self.acc.calls))  # criatura fora da caça: espera

    def test_stays_on_unfilled_slot_before_filling_next(self):
        # espaco 1 sem criatura da caça e sem troca possivel: NAO pula pro espaco 2 (que tem Troll da caça)
        first = prey_slot(["Bat"], free=False)
        second = dict(prey_slot(["Troll", "Rat"]), index=1)
        self.acc.prey = [first, second]
        self.run_prey()
        self.assertFalse(any(c[0] == "prey_choose" for c in self.acc.calls))
        self.assertNotIn("prey_reroll", names(self.acc))

    def test_fills_next_slot_only_after_first_is_filled(self):
        first = prey_slot(["Troll"])
        second = dict(prey_slot(["Rat", "Troll"]), index=1)
        self.acc.prey = [first, second]
        self.run_prey()
        self.assertIn(("prey_choose", 0, "Troll"), self.acc.calls)
        self.assertIn(("prey_choose", 1, "Troll"), self.acc.calls)

    def test_active_slots_left_alone_and_checked_periodically(self):
        self.acc.prey = [dict(prey_slot([]), state="active", creature="Troll")]
        eng, clock, logs = self.run_prey()
        eng.tick(self.acc)
        self.assertEqual(names(self.acc).count("read_prey"), 1)
        clock.t += 11 * 60
        eng.tick(self.acc)
        self.assertEqual(names(self.acc).count("read_prey"), 2)
        self.assertNotIn("prey_choose", names(self.acc))

    def test_no_prey_outside_hunt(self):
        self.acc.st.phase = "city"
        self.acc.prey = [prey_slot(["Troll"])]
        self.run_prey()
        self.assertNotIn("read_prey", names(self.acc))


GOAL_HUNTS = HUNTS + [{"name": "Cyclops", "level": 20, "creatures": ["Bat", "Cyclops"]},
                      {"name": "Dragon Lair", "level": 45, "creatures": ["Dragon"]}]
GOAL_TASKS = [{"name": "Restos de Rotworm", "creature": "Rotworm", "level": 15},
              {"name": "Dedos de Cyclops", "creature": "Cyclops", "level": 30},
              {"name": "Couros de Dragão", "creature": "Dragon", "level": 50}]


class GoalsEngineTest(unittest.TestCase):
    def make(self, acc, **goals):
        conf = {"enabled": True, "tasks": [], "bestiary": [], "level_over": 12}
        conf.update(goals)
        eng, clock, logs = make(acc, goals=conf)
        eng.hunts, eng.tasks = GOAL_HUNTS, GOAL_TASKS
        return eng, clock, logs

    def test_bestiary_queue_until_goal_reached(self):
        acc = FakeAccount(phase="city")
        eng, clock, logs = self.make(acc, bestiary=["Rotworm", "Bat"])
        eng.tick(acc)
        eng.tick(acc)       # bestiary na Cyclopedia (nada)
        eng.tick(acc)       # tasks (nada)
        eng.tick(acc)
        self.assertEqual(acc.calls[-1][:2], ("start_hunt", "Rotworms"))
        acc.st.tracker_titles = ["Rotworm: 500 de 500 kills · faltam 0.", "Carrion Worm: 10 de 250 kills · faltam 240."]
        eng.tick(acc)
        self.assertTrue(any("bestiary Rotworm completo" in line for line in logs))
        clock.t += 21                                                # espera depois de iniciar uma caça
        eng.tick(acc)
        self.assertEqual(acc.calls[-1][:2], ("start_hunt", "Cyclops"))

    def test_rule_hunt_when_no_goal(self):
        acc = FakeAccount(phase="city")
        eng, clock, logs = self.make(acc)
        eng.cfg["hunt"] = "Troll Cave"
        for _ in range(3):
            eng.tick(acc)
        self.assertEqual(acc.calls[-1], ("start_hunt", "Troll Cave", "Normal"))


class CurrentHuntTest(unittest.TestCase):
    def test_reads_hunt_name_when_tracker_shows_tasks(self):
        acc = FakeAccount(phase="hunting", tracker=[])        # rastreador mostrando tasks: sem criaturas
        acc.hunt_name = "Troll Cave"
        eng, clock, logs = make(acc, hunt="Rotworms")
        eng.tick(acc)       # loot (e le a caça 1 vez)
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc).count("current_hunt"), 1)
        self.assertEqual(acc.calls[-1][:2], ("start_hunt", "Rotworms"))


class PreyWaitsHuntTest(unittest.TestCase):
    def test_no_prey_while_about_to_switch(self):
        acc = FakeAccount(phase="hunting", tracker=TROLLS)
        acc.prey = [prey_slot(["Troll"])]
        eng, clock, logs = make(acc, hunt="Rotworms", prey={"enabled": True})
        eng.tick(acc)
        eng.tick(acc)
        self.assertNotIn("read_prey", names(acc))


class GoalDifficultyTest(unittest.TestCase):
    def make(self, acc, **goals):
        conf = {"enabled": True, "tasks": [], "bestiary": [], "level_over": 12, "difficulty": {}}
        conf.update(goals)
        eng, clock, logs = make(acc, goals=conf)
        eng.hunts, eng.tasks = GOAL_HUNTS, GOAL_TASKS
        return eng, clock, logs

    def test_same_hunt_wrong_difficulty_restarts(self):
        acc = FakeAccount(phase="hunting", tracker=["Carrion Worm", "Rotworm"])
        acc.st.difficulty = "Normal"
        acc.bestiary = {}
        eng, clock, logs = self.make(acc, bestiary=["Rotworm"], difficulty={"Rotworm": "Fácil"})
        for _ in range(5):
            eng.tick(acc)
        self.assertIn(("change_difficulty", "Fácil"), acc.calls)        # so a dificuldade (ALTERAR), sem reiniciar a caça
        self.assertNotIn(("start_hunt", "Rotworms", "Fácil"), acc.calls)
        self.assertTrue(any("trocando a dificuldade" in line for line in logs))
        n = names(acc).count("start_hunt")
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(names(acc).count("start_hunt"), n)       # ja na certa: nao troca de novo

    def test_cyclopedia_bestiary_completes_goal(self):
        acc = FakeAccount(phase="city")
        acc.bestiary = {"rotworm": [500, 500]}
        eng, clock, logs = self.make(acc, bestiary=["Rotworm", "Bat"])
        for _ in range(4):
            eng.tick(acc)
        self.assertIn("read_bestiary", names(acc))
        self.assertTrue(any("bestiary rotworm completo" in line for line in logs))
        self.assertEqual(acc.calls[-1][:2], ("start_hunt", "Cyclops"))


class UserWindowTest(unittest.TestCase):
    def test_user_window_is_never_closed_and_bot_waits(self):
        acc = FakeAccount(phase="city")
        acc.user_window = True
        acc.st.modals = ["Escolher Hunt"]               # o usuario abriu a lista de caças
        eng, clock, logs = make(acc, hunt="Troll Cave")
        eng.tick(acc)
        eng.tick(acc)
        self.assertEqual(set(names(acc)), {"dismiss"})   # nem loot, nem caça: so' tentou avisos conhecidos
        self.assertNotIn("close_windows", names(acc))
        acc.st.modals = []                               # usuario fechou
        clock.t += 30
        eng.tick(acc)
        self.assertNotIn("start_hunt", names(acc))       # ainda dentro do minuto de espera
        clock.t += 31
        eng.tick(acc)
        eng.tick(acc)
        self.assertIn("start_hunt", names(acc))
        self.assertEqual(sum("janela aberta pelo usuário" in line for line in logs), 1)


class AutoBossTest(unittest.TestCase):
    def test_auto_boss_once_per_day_after_midnight(self):
        acc = FakeAccount(phase="city")
        eng, clock, logs = make(acc, boss={"enabled": True, "time": "00:01", "hold_minutes": 60})
        clock.t = datetime.datetime(2026, 11, 22, 0, 0).timestamp()
        eng.tick(acc)
        self.assertNotIn("start_auto_boss", names(acc))           # antes de 00:01: nada
        clock.t = datetime.datetime(2026, 11, 22, 0, 2).timestamp()
        eng.tick(acc)
        self.assertEqual(names(acc).count("start_auto_boss"), 1)  # 00:02: dispara
        clock.t += 60
        eng.tick(acc)
        self.assertEqual(names(acc).count("start_auto_boss"), 1)  # mesmo dia: nao repete

    def test_holds_until_last_boss_finishes(self):
        acc = FakeAccount(phase="city")
        acc.boss_result = ("iniciado", "Boss Final")
        acc.boss_still = True
        eng, clock, logs = make(acc, boss={"enabled": True, "time": "00:01", "max_hours": 4})
        clock.t = datetime.datetime(2026, 11, 22, 0, 2).timestamp()
        eng.tick(acc)                                    # dispara a fila
        self.assertEqual(names(acc).count("start_auto_boss"), 1)
        for _ in range(3):                               # ultimo ainda pendente: nao mexe (sem novas acoes)
            clock.t += 61
            n = len(acc.calls)
            eng.tick(acc)
            self.assertEqual(len(acc.calls), n + 1)      # so o boss_pending (checagem)
        acc.boss_still = False                           # ultimo terminou: volta as funcoes
        clock.t += 61
        eng.tick(acc)
        self.assertTrue(any("terminou" in line for line in logs))
        self.assertIsNone(eng.boss_last)


class FakeWarzone(FakeAccount):
    """Conta com a Warzone: 'iniciada' liga o combate (tela de hunting) ate o teste desligar."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.wz_result = "iniciada"
        self.wz_running = False

    def warzone_start(self):
        self._call("warzone_start")
        if self.wz_result == "iniciada":
            self.wz_running = True
            self.st.phase = "hunting"
        return self.wz_result

    def warzone_running(self):
        self._call("warzone_running")
        return self.wz_running


class WarzoneTests(unittest.TestCase):
    ON = {"enabled": True, "max_minutes": 30}

    def test_inicia_uma_vez_por_dia_e_espera_terminar(self):
        acc = FakeWarzone(phase="city")
        eng, clock, logs = make(acc, warzone=self.ON)
        eng.tick(acc)
        self.assertEqual(acc.calls.count(("warzone_start",)), 1)
        self.assertGreater(eng.warzone_until, clock())
        self.assertTrue(any("warzone: iniciada" in line for line in logs))
        clock.t += 60
        eng.tick(acc)                                    # ainda rodando: nao inicia de novo
        self.assertEqual(acc.calls.count(("warzone_start",)), 1)
        acc.wz_running = False                           # acabou: volta as funcoes
        clock.t += 20
        eng.tick(acc)
        self.assertEqual(eng.warzone_until, 0)
        acc.st.phase = "city"
        clock.t += 600
        eng.tick(acc)                                    # mesmo dia: nao repete
        self.assertEqual(acc.calls.count(("warzone_start",)), 1)

    def test_ja_feita_marca_o_dia_sem_esperar(self):
        acc = FakeWarzone(phase="city")
        acc.wz_result = "ja feita"
        eng, clock, logs = make(acc, warzone=self.ON)
        eng.tick(acc)
        self.assertEqual(eng.warzone_until, 0)
        self.assertTrue(any("já fez a de hoje" in line for line in logs))
        eng.tick(acc)
        self.assertEqual(acc.calls.count(("warzone_start",)), 1)

    def test_indisponivel_tenta_de_novo_em_15_min(self):
        acc = FakeWarzone(phase="city")
        acc.wz_result = "indisponivel (Em andamento; fora de combate: False)"
        eng, clock, logs = make(acc, warzone=self.ON)
        eng.tick(acc)
        self.assertEqual(eng.warzone_until, 0)
        clock.t += 600
        eng.tick(acc)                                    # ainda em espera (15 min)
        self.assertEqual(acc.calls.count(("warzone_start",)), 1)
        clock.t += 400
        eng.tick(acc)                                    # passou 15 min: tenta de novo
        self.assertEqual(acc.calls.count(("warzone_start",)), 2)

    def test_retoma_a_espera_depois_de_reiniciar(self):
        acc = FakeWarzone(phase="hunting")
        memory = _MemoryStub({"warzone_hold": {"until": 1000.0 + 1200, "by": "conta"}})
        eng, clock, logs = make(acc, warzone=self.ON)
        eng.memory = memory
        eng.warzone_until, eng.warzone_by = 1000.0 + 1200, "conta"
        acc.wz_running = True
        eng.tick(acc)                                    # segue esperando (nao mexe)
        self.assertEqual(acc.calls.count(("warzone_start",)), 0)
        self.assertEqual(acc.calls.count(("warzone_running",)), 1)


class _MemoryStub:
    def __init__(self, data):
        self.data = dict(data)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value


if __name__ == "__main__":
    unittest.main()


class PreyStopTest(unittest.TestCase):
    """Botao Parar tem que interromper a caça de criatura dentro da Prey (antes o loop de trocas nao olhava)."""

    def test_stop_during_prey_reroll_loop_ends_it(self):
        import threading
        acc = FakeAccount(phase="hunting", tracker=TROLLS)
        acc.st.kills = {"Troll": 40}
        acc.st.gold = "9.000.000"
        acc.prey = [prey_slot(["Bat"], free=False)]
        acc.prey[0]["reroll"]["gold"] = 100
        acc.prey_lists = [["Bat"]] * 500          # nunca acha (Bat nao e da caca)
        conf = {"enabled": True, "mode": "until_found", "gold_per_day": 0, "reserve_gold": 0}
        eng, clock, logs = make(acc, hunt="Troll Cave", prey=dict(conf, enabled=True))
        stop = threading.Event()
        eng.stop_event = stop
        eng.tick(acc)                              # loot
        original = acc.prey_reroll

        def reroll_then_stop(index, max_price=0):
            original(index, max_price)
            if names(acc).count("prey_reroll") >= 3:
                stop.set()

        acc.prey_reroll = reroll_then_stop
        eng.tick(acc)                              # prey
        self.assertLessEqual(names(acc).count("prey_reroll"), 3)
        self.assertTrue(any("parada" in m for m in logs), logs[-8:])
