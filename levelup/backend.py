"""Ponte entre o banco (Python) e a interface (QML)."""

import os

from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, QDate

from datetime import datetime

import sys

from . import __version__
from . import inbox_reader
from . import report
from . import system
from . import telegram_bot
from . import xp as xprules
from . import db as dbmod
from .db import Database


class _BotActions:
    """O que o bot do Telegram pode fazer no app: concluir e desfazer missões."""

    def __init__(self, backend):
        self.backend = backend

    def complete(self, task_id, amount, ref):
        return self.backend._register(task_id, amount, ref)

    def undo(self, event_id):
        db = self.backend.db
        ev = db.conn.execute("SELECT * FROM xp_events WHERE id = ?", (event_id,)).fetchone()
        if ev is None or ev["task_id"] is None:
            return {"ok": False, "reason": ""}      # já foi desfeito pelo PC: tenta o anterior
        task = db.get_task(ev["task_id"])
        if task is None:
            return {"ok": False, "reason": ""}
        ref = datetime.strptime(ev["created_at"], "%Y-%m-%d %H:%M:%S")
        events = db._period_events(task["id"], task["recurrence"], ref)
        if not events or events[-1]["id"] != event_id:
            return {"ok": False, "reason": f"“{task['title']}” foi registrada de novo no PC "
                                           "depois disso. Desfaça por lá."}
        result = db.undo_task(task["id"], ref)
        if result["ok"]:
            self.backend.refresh()
        return {"ok": result["ok"], "reason": result["reason"], "title": task["title"]}


class Backend(QObject):
    dataChanged = Signal()
    settingsChanged = Signal()
    levelUp = Signal(str, str, str, int)    # tipo ("geral"/"skill"), nome, ícone, novo nível
    xpGained = Signal(int, str, str, str, int, int)  # xp, skills, ícone, detalhe, ouro, dano no chefe
    bossHit = Signal(int)                   # dano causado
    bossDefeated = Signal(str, str)         # nome, ícone
    summaryChanged = Signal()
    villageReady = Signal(str)              # já dá pra concluir este pedido
    villageCompleted = Signal(str, str, str, str, int)  # tipo, título, ícone, o que muda, capítulo
    achievementUnlocked = Signal(str, str, str, str, str, bool)  # nome, nível, cor, ícone, título novo, secreta
    notice = Signal(str, str)               # ícone, texto (avisos rápidos, ex: desfazer bloqueado)
    minionDefeated = Signal(str, str, int)  # nome, ícone, ouro
    minionHit = Signal(int)                 # dano no capanga do dia
    telegramChanged = Signal()
    reportChanged = Signal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self._skills = []
        self._tasks = []
        self._profile = {}
        self._history = []
        self._stats = {}
        self._boss = {}
        self._minion = {}
        self._village = {}
        self._achievements = {}
        self._archive = []
        self._in_action = False
        self._unlocks_now = 0
        self._last_unlocks = []
        self._summary = {}
        self._summary_pending = False
        self._today = QDate.currentDate()
        self._ui_ready = False          # avisos da abertura esperam a tela carregar
        self._pending_notices = []
        self._tg_state = "off"
        self._tg_detail = ""
        self._tg = telegram_bot.TelegramLink(self)
        self._tg.updatesArrived.connect(self._on_telegram_updates)
        self._tg.stateChanged.connect(self._on_telegram_state)
        self._tg.checked.connect(self._on_telegram_checked)
        self._bot = telegram_bot.BotBrain(db, _BotActions(self))
        self._tg_candidate = ""
        self._report_at = None          # quando o relatório pro Claude foi gravado
        self._report_error = ""
        if self.db.get_setting("telegram_token", ""):
            self._tg_state = "starting"
        self.refresh()
        self._summary = self.db.weekly_summary()
        self._summary_pending = self.db.summary_pending()

        # se o app ficar aberto na virada do dia, diárias/semanais resetam sozinhas
        self._clock = QTimer(self)
        self._clock.setInterval(60_000)
        self._clock.timeout.connect(self._check_day)
        # recados do Bardo UP (desligados na versão Windows, ver inbox_reader): ao carregar e a cada minuto
        self._clock.timeout.connect(self.checkInbox)
        self._clock.start()

    def _with_review(self, skills):
        """Junta em cada skill o review (último XP, tendência, selo) e a fala do morador."""
        review = self.db.skill_review()
        day = QDate.currentDate().toJulianDay()
        for s in skills:
            r = dict(review.get(s["id"], {}))
            who = telegram_bot.miss_line(s["name"], day + s["id"])
            r["residentIcon"], r["residentName"], r["residentLine"] = who["icon"], who["name"], who["line"]
            s["review"] = r
        return skills

    def _check_day(self):
        today = QDate.currentDate()
        if today != self._today:
            self._today = today
            self.refresh()
            self._load_summary()
            self.updateReport()     # relatório pro Claude: um por dia, na virada

    def _load_summary(self):
        self._summary = self.db.weekly_summary()
        self._summary_pending = self.db.summary_pending()
        self.summaryChanged.emit()

    def refresh(self):
        self.db.ensure_village()
        self.db.ensure_boss()
        self._news_from_minions()
        self._village = self.db.village()
        unlocks = self.db.sync_achievements()
        self._achievements = self.db.achievements_view()
        self._boss = self.db.boss()
        self._minion = self.db.minion()
        self._skills = self._with_review(self.db.skills())
        self._tasks = self.db.tasks()
        self._profile = self.db.profile()
        self._history = self.db.history()
        self._stats = self.db.stats()
        self._archive = self.db.summary_archive()
        self.dataChanged.emit()
        self._unlocks_now = len(unlocks)
        self._last_unlocks = unlocks
        for u in unlocks:
            self.achievementUnlocked.emit(u["name"], u["tierName"], u["tierColor"], u["icon"],
                                          u["title"] if u["newTitle"] else "", u["secret"])
        if unlocks and not self._in_action:
            self._play("achievement")

    def _news_from_minions(self):
        """Capangas que fugiram (na virada do dia ou com o app fechado) viram um aviso só."""
        news = self.db.take_minion_news()
        if not news:
            return
        heal = sum(n["heal"] for n in news)
        if len(news) == 1:
            n = news[0]
            text = (f"{n['name']} fugiu e curou {heal} de vida do chefe" if heal
                    else f"{n['name']} fugiu sem ser derrotado")
        else:
            text = (f"{len(news)} capangas fugiram e curaram {heal} de vida do chefe" if heal
                    else f"{len(news)} capangas fugiram sem ser derrotados")
        self._say("🏃", text)

    def _say(self, icon, text):
        if self._ui_ready:
            self.notice.emit(icon, text)
        else:
            self._pending_notices.append((icon, text))

    @Slot()
    def flushNotices(self):
        """A tela já carregou: mostra os avisos que chegaram na abertura."""
        self._ui_ready = True
        pending, self._pending_notices = self._pending_notices, []
        if pending:
            icon, _ = pending[-1]
            self.notice.emit(icon, "  ·  ".join(t for _, t in pending))
        self.checkInbox()   # textos ouvidos no Bardo UP enquanto o Level UP estava fechado
        self._start_telegram()   # missões marcadas no celular com o app fechado
        self.updateReport()      # relatório pro Claude sempre fresco ao abrir

    # ---------- propriedades lidas pelo QML ----------

    def _get_skills(self):
        return self._skills

    def _get_tasks(self):
        return self._tasks

    def _get_profile(self):
        return self._profile

    def _get_history(self):
        return self._history

    def _get_stats(self):
        return self._stats

    def _get_boss(self):
        return self._boss

    def _get_minion(self):
        return self._minion

    def _get_village(self):
        return self._village

    def _get_achievements(self):
        return self._achievements

    def _get_archive(self):
        return self._archive

    def _get_summary(self):
        if not self._summary:
            self._summary = self.db.weekly_summary()
        return self._summary

    def _get_summary_pending(self):
        return self._summary_pending

    def _get_difficulties(self):
        return [{"key": k, "label": v[0], "xp": v[1], "extraXp": xprules.secondary_xp(v[1])}
                for k, v in xprules.DIFFICULTIES.items()]

    def _get_recurrences(self):
        return [{"key": k, "label": v} for k, v in xprules.RECURRENCES.items()]

    def _get_sound(self):
        return self.db.get_setting("sound", "1") == "1"

    def _get_autostart(self):
        return system.autostart_enabled()

    def _get_version(self):
        return __version__

    def _get_collapsed(self):
        raw = self.db.get_setting("collapsed_sections", "")
        return [k for k in raw.split(",") if k]

    skills = Property("QVariantList", _get_skills, notify=dataChanged)
    tasks = Property("QVariantList", _get_tasks, notify=dataChanged)
    profile = Property("QVariantMap", _get_profile, notify=dataChanged)
    history = Property("QVariantList", _get_history, notify=dataChanged)
    stats = Property("QVariantMap", _get_stats, notify=dataChanged)
    boss = Property("QVariantMap", _get_boss, notify=dataChanged)
    minion = Property("QVariantMap", _get_minion, notify=dataChanged)
    village = Property("QVariantMap", _get_village, notify=dataChanged)
    achievements = Property("QVariantMap", _get_achievements, notify=dataChanged)
    summaryArchive = Property("QVariantList", _get_archive, notify=dataChanged)
    weeklySummary = Property("QVariantMap", _get_summary, notify=summaryChanged)
    summaryPending = Property(bool, _get_summary_pending, notify=summaryChanged)
    difficulties = Property("QVariantList", _get_difficulties, constant=True)
    recurrences = Property("QVariantList", _get_recurrences, constant=True)
    soundEnabled = Property(bool, _get_sound, notify=settingsChanged)
    autostartEnabled = Property(bool, _get_autostart, notify=settingsChanged)
    appVersion = Property(str, _get_version, constant=True)
    collapsedSections = Property("QVariantList", _get_collapsed, notify=settingsChanged)

    # ---------- ações ----------
    def _play(self, name):
        if self._get_sound():
            system.play(name)

    def _register(self, task_id, amount=None, ref=None):
        """Registra a missão e devolve o que aconteceu (pro bot do Telegram contar)."""
        self._in_action = True
        try:
            return self._register_inner(task_id, amount, ref)
        finally:
            self._in_action = False

    def _register_inner(self, task_id, amount=None, ref=None):
        task = self.db.get_task(task_id)
        if task is None:
            return None
        before_general = self._profile.get("level", 1)
        boss_before = dict(self._boss)
        minion_before = dict(self._minion)
        ready_before = self._village.get("readyCount", 0)
        involved = [task["skill_id"]] + [e["id"] for e in self.db.extra_skills(task_id)]
        before = {sid: xprules.level_info(self.db.skill_total_xp(sid), xprules.SKILL_BASE)["level"]
                  for sid in involved}

        event = self.db.complete_task(task_id, ref=ref, amount=amount)
        if event is None:
            return None
        # capanga do dia: o ouro dele entra antes do refresh (conta pros pedidos da vila)
        beaten = self.db.check_minion_defeat(ref)
        self.refresh()
        unlocked = self._unlocks_now
        unlocks = list(self._last_unlocks)
        levelups = []

        label = " + ".join(s["name"] for s in event["skills"])
        detail = ""
        if event["target"]:
            detail = f'{event["progress"]}/{event["target"]} {event["unit"]}'.strip()

        leveled = False
        for s in event["skills"]:
            after = xprules.level_info(self.db.skill_total_xp(s["id"]), xprules.SKILL_BASE)["level"]
            if after > before.get(s["id"], after):
                self.levelUp.emit("skill", s["name"], s["icon"], after)
                levelups.append({"kind": "skill", "name": s["name"], "icon": s["icon"], "level": after})
                leveled = True
        after_general = self._profile.get("level", 1)
        if after_general > before_general:
            self.levelUp.emit("geral", self._profile.get("name", ""), "👑", after_general)
            levelups.append({"kind": "geral", "name": "", "icon": "👑", "level": after_general})
            leveled = True

        # chefe semanal
        boss_won = False
        hit = 0
        if boss_before and not boss_before.get("defeated") \
                and self._boss.get("id") == boss_before.get("id"):
            hit = max(0, self._boss.get("damage", 0) - boss_before.get("damage", 0))
        self.xpGained.emit(event["xp"], label, event["skillIcon"], detail, event["gold"], hit)
        if hit > 0:
            self.bossHit.emit(hit)
        if boss_before and not boss_before.get("defeated"):
            if self.db.check_boss_defeat(ref):
                self._boss = self.db.boss()
                self.dataChanged.emit()
                self.bossDefeated.emit(self._boss["name"], self._boss["icon"])
                boss_won = True
                if task["difficulty"] == "epic":
                    self.db.set_setting("epic_finisher", "1")
                self.refresh()   # vitória pode liberar conquistas de chefe
                unlocked += self._unlocks_now
                unlocks += self._last_unlocks

        if minion_before and not minion_before.get("defeated") \
                and self._minion.get("key") == minion_before.get("key"):
            m_hit = minion_before.get("hp", 0) - self._minion.get("hp", 0)
            if m_hit > 0:
                self.minionHit.emit(m_hit)
        if beaten:
            self.minionDefeated.emit(beaten["name"], beaten["icon"], beaten["gold"])
            self._say("⚔️", f"{beaten['name']} derrotado! +{beaten['gold']} de ouro no cofre")

        # vila: avisa quando o ouro já dá pra concluir algum pedido
        if self._village.get("readyCount", 0) > ready_before:
            self.villageReady.emit(self._village.get("readyTitle", ""))

        if leveled or boss_won:
            self._play("levelup")
        elif unlocked:
            self._play("achievement")
        elif beaten:
            self._play("coin")
        elif event["completes"]:
            self._play("complete")
        else:
            self._play("progress")
        return {
            "event": event,
            "bossHit": hit,
            "bossName": boss_before.get("name", ""),
            "bossIcon": boss_before.get("icon", ""),
            "bossWon": boss_won,
            "bossHp": self._boss.get("hp", 0),
            "minionBeaten": beaten,
            "levelups": levelups,
            "unlocks": [{"name": u["name"], "tier": u["tierName"], "icon": u["icon"],
                         "title": u["title"] if u["newTitle"] else ""} for u in unlocks],
        }

    # ---------- recados do Bardo UP ----------
    @Slot()
    def checkInbox(self):
        """Textos finalizados no Bardo UP viram XP na skill Mente (ou Inglês)."""
        if self._in_action or not self._ui_ready:
            return  # antes da tela carregar, os avisos se perderiam: o recado espera
        self._in_action = True
        try:
            self._check_inbox_inner()
        finally:
            self._in_action = False

    def _check_inbox_inner(self):
        english = self.db.english_skill_id()
        if english is None:
            return
        before_general = self._profile.get("level", 1)
        boss_before = dict(self._boss)
        minion_before = dict(self._minion)
        ready_before = self._village.get("readyCount", 0)
        before_skill = xprules.level_info(self.db.skill_total_xp(english), xprules.SKILL_BASE)["level"]
        try:
            applied = inbox_reader.process_inbox(self.db)
        except Exception as exc:  # um recado com problema não pode derrubar o Level UP
            print(f"levelup: erro ao ler recados do Bardo UP: {exc}", file=sys.stderr)
            return
        if not applied:
            return
        # capanga do dia: o ouro dele entra antes do refresh (como numa missão)
        beaten = self.db.check_minion_defeat()
        self.refresh()
        unlocked = self._unlocks_now

        xp = sum(e["xp"] for e in applied)
        gold = sum(e["gold"] for e in applied)
        first = applied[0]
        detail = f"🎧 {first['title']}" if len(applied) == 1 else f"🎧 {len(applied)} textos ouvidos no Bardo UP"
        hit = 0
        if boss_before and not boss_before.get("defeated") \
                and self._boss.get("id") == boss_before.get("id"):
            hit = max(0, self._boss.get("damage", 0) - boss_before.get("damage", 0))
        self.xpGained.emit(xp, first["skillName"], first["skillIcon"], detail, gold, hit)
        if hit > 0:
            self.bossHit.emit(hit)

        leveled = False
        after_skill = xprules.level_info(self.db.skill_total_xp(english), xprules.SKILL_BASE)["level"]
        if after_skill > before_skill:
            self.levelUp.emit("skill", first["skillName"], first["skillIcon"], after_skill)
            leveled = True
        after_general = self._profile.get("level", 1)
        if after_general > before_general:
            self.levelUp.emit("geral", self._profile.get("name", ""), "👑", after_general)
            leveled = True

        boss_won = False
        if boss_before and not boss_before.get("defeated"):
            if self.db.check_boss_defeat():
                self._boss = self.db.boss()
                self.dataChanged.emit()
                self.bossDefeated.emit(self._boss["name"], self._boss["icon"])
                boss_won = True
                self.refresh()
                unlocked += self._unlocks_now

        if minion_before and not minion_before.get("defeated") \
                and self._minion.get("key") == minion_before.get("key"):
            m_hit = minion_before.get("hp", 0) - self._minion.get("hp", 0)
            if m_hit > 0:
                self.minionHit.emit(m_hit)
        if beaten:
            self.minionDefeated.emit(beaten["name"], beaten["icon"], beaten["gold"])
            self._say("⚔️", f"{beaten['name']} derrotado! +{beaten['gold']} de ouro no cofre")

        if self._village.get("readyCount", 0) > ready_before:
            self.villageReady.emit(self._village.get("readyTitle", ""))

        if leveled or boss_won:
            self._play("levelup")
        elif unlocked:
            self._play("achievement")
        elif beaten:
            self._play("coin")
        else:
            self._play("complete")

    @Slot(int)
    def completeTask(self, task_id):
        """Conclui a missão (em missões com progresso, completa o que falta)."""
        self._register(task_id)

    @Slot(int, int)
    def addProgress(self, task_id, amount):
        if amount > 0:
            self._register(task_id, amount)

    @Slot(int)
    def undoTask(self, task_id):
        result = self.db.undo_task(task_id)
        if result["ok"]:
            self.refresh()
        elif result["reason"]:
            self.notice.emit("🪙", result["reason"])

    @Slot(str, int, str, str, int, str, "QVariantList", int)
    def addTask(self, title, skill_id, difficulty, recurrence, target, unit, extras, weekdays=127):
        if title.strip() and skill_id > 0:
            self.db.add_task(title, skill_id, difficulty, recurrence, target, unit,
                             [int(x) for x in extras], weekdays=weekdays)
            self.refresh()

    @Slot(int, str, int, str, str, int, str, "QVariantList", int)
    def updateTask(self, task_id, title, skill_id, difficulty, recurrence, target, unit, extras,
                   weekdays=127):
        if title.strip() and skill_id > 0:
            # os dias só valem pra diária; nas outras, fica como estava
            self.db.update_task(task_id, title, skill_id, difficulty, recurrence, target, unit,
                                [int(x) for x in extras],
                                weekdays=weekdays if recurrence == "daily" else None)
            self.refresh()

    @Slot(int)
    def deleteTask(self, task_id):
        self.db.archive_task(task_id)
        self.refresh()

    @Slot(str, str, str)
    def addSkill(self, name, icon, color):
        if name.strip():
            self.db.add_skill(name, icon, color)
            self.refresh()

    @Slot(int, str, str, str)
    def updateSkill(self, skill_id, name, icon, color):
        if name.strip():
            self.db.update_skill(skill_id, name, icon, color)
            self.refresh()

    @Slot(int)
    def deleteSkill(self, skill_id):
        self.db.archive_skill(skill_id)
        self.refresh()

    @Slot(str)
    def setPlayerName(self, name):
        if name.strip():
            self.db.set_setting("player_name", name.strip())
            self.refresh()

    # ---------- vila ----------
    @Slot(int, int)
    def deliverGold(self, request_id, amount):
        result = self.db.deliver(request_id, amount)
        if result is None:
            return
        self._in_action = True
        try:
            self.refresh()
        finally:
            self._in_action = False
        if result["completed"]:
            self.villageCompleted.emit(result["kind"], result["title"], result["icon"],
                                       result["change"], result["chapter"])
            self._play("levelup")
        elif self._unlocks_now:
            self._play("achievement")
        else:
            self._play("coin")

    # ---------- títulos ----------
    @Slot(str)
    def equipTitle(self, key):
        self.db.set_setting("equipped_title", key)
        self.refresh()

    # ---------- raio-x da skill ----------
    @Slot(int, int, result="QVariantMap")
    def skillXray(self, skill_id, days):
        return self.db.skill_xray(skill_id, days)

    @Slot(result="QVariantMap")
    def bestiary(self):
        return self.db.bestiary()

    # ---------- resumo semanal ----------
    @Slot(str, result="QVariantMap")
    def summaryFor(self, start):
        from datetime import datetime as _dt
        return self.db.weekly_summary(start=_dt.strptime(start, "%Y-%m-%d"))

    @Slot()
    def dismissSummary(self):
        self.db.mark_summary_seen()
        self._summary_pending = False
        self.summaryChanged.emit()

    # ---------- bot do Telegram ----------
    def _get_tg_state(self):
        state = self._tg_state
        if state in ("on", "starting") and not self.db.get_setting("telegram_chat_id", ""):
            return "waiting"
        return state

    def _get_tg_detail(self):
        return self._tg_detail

    def _get_tg_bot(self):
        return self.db.get_setting("telegram_bot", "")

    telegramState = Property(str, _get_tg_state, notify=telegramChanged)
    telegramDetail = Property(str, _get_tg_detail, notify=telegramChanged)
    telegramBot = Property(str, _get_tg_bot, notify=telegramChanged)

    def _start_telegram(self):
        token = self.db.get_setting("telegram_token", "")
        if not token or self._tg.running():
            return
        self._tg_state = "starting"
        self._tg.start(token, self.db.get_setting("telegram_offset", "0"))
        self.telegramChanged.emit()

    @Slot(str)
    def connectTelegram(self, token):
        token = (token or "").strip()
        if not telegram_bot.valid_token(token):
            self._tg_state = "error"
            self._tg_detail = ("Isso não parece o código do bot. Ele tem um número, dois pontos e "
                               "uma sequência de letras, tipo 123456789:AAH...")
            self.telegramChanged.emit()
            return
        self._tg_candidate = token
        self._tg_state = "checking"
        self._tg_detail = ""
        self.telegramChanged.emit()
        self._tg.check(token)

    def _on_telegram_checked(self, ok, username, error):
        token, self._tg_candidate = self._tg_candidate, ""
        if not token:
            return
        if not ok:
            self._tg_state = "error"
            self._tg_detail = error
            self.telegramChanged.emit()
            return
        if token != self.db.get_setting("telegram_token", ""):
            for key in ("telegram_chat_id", "telegram_offset", "telegram_buttons",
                        "telegram_pending", "telegram_undo", "telegram_context"):
                self.db.set_setting(key, "", commit=False)
        self.db.set_setting("telegram_token", token, commit=False)
        self.db.set_setting("telegram_bot", username)
        self._tg.stop()
        self._tg_detail = ""
        self._start_telegram()

    @Slot()
    def disconnectTelegram(self):
        self._tg.stop()
        for key in ("telegram_token", "telegram_bot", "telegram_chat_id", "telegram_offset",
                    "telegram_buttons", "telegram_pending", "telegram_undo", "telegram_context"):
            self.db.set_setting(key, "", commit=False)
        self.db.conn.commit()
        self._tg_state = "off"
        self._tg_detail = ""
        self.telegramChanged.emit()

    def _on_telegram_state(self, state, detail):
        if not self.db.get_setting("telegram_token", ""):
            return
        self._tg_state = state
        self._tg_detail = detail
        if state == "error":
            self._tg.stop()
        self.telegramChanged.emit()

    def _on_telegram_updates(self, updates):
        if not self.db.get_setting("telegram_token", ""):
            return
        was_bound = bool(self.db.get_setting("telegram_chat_id", ""))
        for update in sorted(updates, key=lambda u: u["update_id"]):
            offset = int(self.db.get_setting("telegram_offset", "0") or 0)
            if update["update_id"] < offset:
                continue      # já tratado (o app caiu antes de avisar o Telegram)
            self.db.set_setting("telegram_offset", str(update["update_id"] + 1))
            try:
                answer = self._bot.handle_update(update, now=dbmod.now())
            except Exception as exc:  # uma mensagem com problema não pode derrubar o app
                print(f"levelup: erro no bot do Telegram: {exc}", file=sys.stderr)
                continue
            if not answer:
                continue
            chat_id, replies = answer
            for text, keyboard in replies:
                self._tg.send(chat_id, text, keyboard)
        if not was_bound and self.db.get_setting("telegram_chat_id", ""):
            self._tg_state = "on"
            self.telegramChanged.emit()
            self._say("📱", "Bot do Telegram ligado ao seu celular")

    # ---------- configurações ----------
    @Slot(bool)
    def setSoundEnabled(self, on):
        self.db.set_setting("sound", "1" if on else "0")
        self.settingsChanged.emit()
        if on:
            system.play("complete")

    @Slot(str, bool)
    def setSectionCollapsed(self, key, collapsed):
        """Lembra quais seções da tela de Missões estão minimizadas."""
        keys = [k for k in self._get_collapsed() if k != key]
        if collapsed:
            keys.append(key)
        self.db.set_setting("collapsed_sections", ",".join(keys))
        self.settingsChanged.emit()

    @Slot(result=str)
    def resetProgress(self):
        """Zera o progresso (com backup antes) e devolve onde ficou a cópia."""
        try:
            backup = self.db.reset_progress()
        except Exception:
            return "!erro"      # a transação desfez tudo: o banco ficou como estava
        self._pending_notices = []
        self.refresh()
        self._load_summary()
        self.settingsChanged.emit()
        return self._short_home(backup)

    # ---------- relatório pro Claude (v1.21.0) ----------
    @staticmethod
    def _short_home(path):
        """Caminho pra mostrar na tela. No Linux troca a pasta pessoal por ~. No Windows
        mostra o caminho inteiro, que é o que dá pra colar no Explorer."""
        path = str(path)
        if sys.platform == "win32":
            return path
        home = os.path.expanduser("~")
        return "~" + path[len(home):] if path.startswith(home + os.sep) else path

    def _get_report_path(self):
        path = report.report_path(self.db.path)
        return self._short_home(path) if path else ""

    def _get_report_when(self):
        if self._report_error:
            return ""
        if self._report_at is None:
            return ""
        at = self._report_at
        day = "hoje" if at.date() == datetime.now().date() else at.strftime("%d/%m")
        return f"{day} às {at.strftime('%H:%M')}"

    def _get_report_error(self):
        return self._report_error

    reportPath = Property(str, _get_report_path, notify=reportChanged)
    reportUpdated = Property(str, _get_report_when, notify=reportChanged)
    reportError = Property(str, _get_report_error, notify=reportChanged)

    @Slot(result=bool)
    def updateReport(self):
        """Grava o relatório pro Claude. Nunca derruba o app: se falhar, mostra o motivo no card."""
        try:
            path = report.write_report(self.db)
        except Exception as exc:     # pasta sem permissão, disco cheio...
            self._report_error = f"Não deu pra salvar o relatório ({exc.__class__.__name__})"
            self.reportChanged.emit()
            return False
        if path is None:
            return False
        self._report_at = datetime.now()
        self._report_error = ""
        self.reportChanged.emit()
        return True

    @Slot()
    def openReportFolder(self):
        """Abre a pasta do relatório no gerenciador de arquivos (o Explorer, no Windows)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        folder = report.report_dir(self.db.path)
        if folder is None:
            return
        if not (folder / report.REPORT_NAME).exists():
            self.updateReport()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    @Slot(bool)
    def setAutostartEnabled(self, on):
        system.set_autostart(on)
        self.settingsChanged.emit()
