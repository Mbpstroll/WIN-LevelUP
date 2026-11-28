"""Bot do Telegram: o "controle remoto" do Level UP pelo celular.

Duas partes:
- TelegramLink: conversa com a API do Telegram em segundo plano (busca mensagens com
  getUpdates e envia respostas), só com a biblioteca padrão do Python. Sem servidor
  nem túnel: o app pergunta pro Telegram enquanto está aberto.
- BotBrain: decide o que responder. Não sabe nada de rede, então dá pra testar sem
  internet. Os botões são do teclado fixo do Telegram (cada toque vira uma mensagem
  com data), então até o que for tocado com o PC desligado conta no dia certo quando
  o app abrir.
"""

import json
import queue
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from PySide6.QtCore import QObject, Signal

API = "https://api.telegram.org/bot{token}/{method}"
POLL_SECONDS = 25           # long polling: a resposta chega assim que tiver mensagem
TOKEN_RE = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{30,}$")


class TelegramError(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def call(token, method, params=None, timeout=15):
    """Chama um método da API do Telegram e devolve o 'result'."""
    data = json.dumps(params or {}).encode("utf-8")
    req = urllib.request.Request(API.format(token=token, method=method), data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            raise TelegramError(exc.code, str(exc)) from None
        raise TelegramError(body.get("error_code", exc.code), body.get("description", "")) from None
    if not body.get("ok"):
        raise TelegramError(body.get("error_code", 0), body.get("description", ""))
    return body.get("result")


def valid_token(token: str) -> bool:
    return bool(TOKEN_RE.match((token or "").strip()))


# ---------------------------------------------------------------------------
# rede (em segundo plano)
# ---------------------------------------------------------------------------

class TelegramLink(QObject):
    """Busca mensagens e envia respostas sem travar a tela.

    Os sinais saem de outra thread e o Qt entrega na thread da tela (conexão em fila).
    """
    updatesArrived = Signal(object)         # lista de updates
    stateChanged = Signal(str, str)         # estado ("on", "offline", "error"), detalhe
    checked = Signal(bool, str, str)        # token ok?, @usuario do bot, erro

    def __init__(self, parent=None):
        super().__init__(parent)
        self._gen = 0
        self._token = ""
        self._outbox = queue.Queue()
        self._sender = None

    # ---- verificar o token (botão Conectar) ----
    def check(self, token):
        def run():
            try:
                me = call(token, "getMe")
                self.checked.emit(True, me.get("username", ""), "")
            except TelegramError as exc:
                msg = ("Esse código não é aceito pelo Telegram. Confira se copiou ele inteiro."
                       if exc.code in (401, 404) else f"O Telegram recusou: {exc}")
                self.checked.emit(False, "", msg)
            except Exception:
                self.checked.emit(False, "", "Sem conexão com o Telegram. Confira a internet e tente de novo.")
        threading.Thread(target=run, daemon=True).start()

    # ---- buscar mensagens ----
    def start(self, token, offset=0):
        self.stop()
        self._gen += 1
        self._token = token
        gen = self._gen
        threading.Thread(target=self._poll, args=(gen, token, int(offset or 0)), daemon=True).start()
        if self._sender is None:
            self._sender = threading.Thread(target=self._send_loop, daemon=True)
            self._sender.start()

    def stop(self):
        self._gen += 1       # a thread antiga vê que ficou velha e para sozinha
        self._token = ""

    def running(self):
        return bool(self._token)

    def _poll(self, gen, token, offset):
        wait = 5
        state = ""
        while gen == self._gen:
            try:
                updates = call(token, "getUpdates",
                               {"offset": offset, "timeout": POLL_SECONDS,
                                "allowed_updates": ["message"]},
                               timeout=POLL_SECONDS + 15)
            except TelegramError as exc:
                if gen != self._gen:
                    return
                if exc.code in (401, 404):
                    self.stateChanged.emit("error", "O Telegram não aceita mais esse código. "
                                                    "Conecte de novo com o código do @BotFather.")
                    return
                # 409: outra coisa está lendo esse bot (outro PC ou webhook)
                self.stateChanged.emit("offline", "O Telegram recusou a conexão agora. Tentando de novo…")
                state = "offline"
                time.sleep(wait)
                wait = min(60, wait * 2)
                continue
            except Exception:
                if gen != self._gen:
                    return
                if state != "offline":
                    self.stateChanged.emit("offline", "Sem internet. O bot volta sozinho quando a conexão voltar.")
                    state = "offline"
                time.sleep(wait)
                wait = min(60, wait * 2)
                continue
            if gen != self._gen:
                return
            wait = 5
            if state != "on":
                self.stateChanged.emit("on", "")
                state = "on"
            if updates:
                offset = max(u["update_id"] for u in updates) + 1
                self.updatesArrived.emit(updates)

    # ---- enviar respostas ----
    def send(self, chat_id, text, keyboard=None):
        if not self._token:
            return
        params = {"chat_id": chat_id, "text": text}
        if keyboard is not None:
            params["reply_markup"] = keyboard
        self._outbox.put((self._token, params))

    def _send_loop(self):
        while True:
            token, params = self._outbox.get()
            for attempt in range(4):
                try:
                    call(token, "sendMessage", params, timeout=20)
                    break
                except TelegramError as exc:
                    if exc.code == 429:          # mandou rápido demais: espera e tenta de novo
                        time.sleep(3)
                        continue
                    break
                except Exception:
                    time.sleep(3 * (attempt + 1))


# ---------------------------------------------------------------------------
# moradores de Pedravale
# ---------------------------------------------------------------------------

GUARDIAN = {
    "icon": "🛡️", "name": "Borin, o guardião",
    "done": ["Mais uma pra conta da vila.", "Anotado no livro do portão.",
             "Pedravale agradece.", "Feito e registrado."],
    "progress": ["Um passo de cada vez.", "Anotei esse pedaço.", "Tá andando."],
}

PERSONAS = {
    "corpo": {
        "icon": "🔨", "name": "Tormo, o ferreiro",
        "done": ["Isso aí! Ferro se forja batendo todo dia.", "Braço firme, cabeça boa.",
                 "A bigorna aprovou.", "Mais forte que ontem. Volta amanhã."],
        "progress": ["Bom golpe. Continua batendo.", "O ferro já tá esquentando.",
                     "Metade do serviço é começar."],
    },
    "mente": {
        "icon": "📚", "name": "Elisa, a bibliotecária",
        "done": ["Mais uma página pro grimório da vila.", "Conhecimento guardado na estante.",
                 "Silêncio na biblioteca, mas eu comemorei por dentro.", "Muito bem lido."],
        "progress": ["Marquei onde você parou.", "Boa leitura até aqui.",
                     "Coloquei um marcador nessa página."],
    },
    "alma": {
        "icon": "🕯️", "name": "Irmão Aldo",
        "done": ["A Chama Branca ficou um pouco mais forte hoje.", "Tempo bem gasto é tempo seu.",
                 "Que bom que você parou pra isso.", "O templo acendeu mais uma vela."],
        "progress": ["Devagar também é caminho.", "A chama agradece cada minuto."],
    },
    "criativo": {
        "icon": "🎶", "name": "Lírio, o bardo",
        "done": ["Isso vira música na taverna hoje à noite!", "Que obra! Já tô compondo uma balada.",
                 "A praça inteira aplaudiu.", "Arte feita é arte que existe."],
        "progress": ["Bonito até aqui. Segue no ritmo.", "Já dá pra ouvir a melodia."],
    },
    "programacao": {
        "icon": "⚙️", "name": "Mestra Engrenagem",
        "done": ["As engrenagens da vila giraram mais lisas.", "Funcionou de primeira? Desconfio, mas aceito.",
                 "Mais um mecanismo montado.", "Tic, tac, clique. Perfeito."],
        "progress": ["Peça encaixada. Faltam as outras.", "O mecanismo tá tomando forma."],
    },
}

# o que o morador diz quando a skill está enferrujando (tooltip do selo, v1.20.0)
MISS = {
    "corpo": ["A forja anda fria sem você.", "Ferro parado enferruja, sabia?",
              "A bigorna tá sentindo sua falta."],
    "mente": ["Seu livro tá juntando poeira na estante.", "Guardei seu lugar na mesa de leitura.",
              "A biblioteca anda quieta demais."],
    "alma": ["Sua vela no templo tá quase apagando.", "Volta quando puder. A chama espera.",
             "Um minuto de calma já reacende tudo."],
    "criativo": ["A taverna tá sem música nova.", "Minha balada sobre você parou no meio.",
                 "Cadê aquela arte toda?"],
    "programacao": ["Umas engrenagens aqui já tão rangendo.", "O mecanismo parou no meio da montagem.",
                    "Óleo nas engrenagens? Tá na hora."],
}
GUARDIAN_MISS = ["Esse lado da vila anda quieto.", "Faz tempo que não anoto nada disso no livro do portão.",
                 "Essa trilha tá criando mato."]

# nomes antigos (bancos de antes da v1.17.0 ou skills renomeadas)
ALIASES = {"fisico": "corpo", "ingles": "mente", "english": "mente", "filosofia": "alma",
           "guitarra": "criativo", "programacao": "programacao", "codigo": "programacao"}

BACK = "⬅️ Voltar"
TODAY = "📋 Hoje"
BOSS = "⚔️ Chefe"
UNDO = "↩️ Desfazer"
COMPLETE = "✅ Completei"
UNDO_KEEP = 20


def _plain(text):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").lower())
                   if unicodedata.category(c) != "Mn").strip()


def persona_for(skill_name):
    key = _plain(skill_name)
    key = ALIASES.get(key, key)
    return PERSONAS.get(key, GUARDIAN)


def miss_line(skill_name, seed=0):
    """Morador da skill e uma frase de saudade. O seed (ex: dia + id da skill) deixa a frase
    fixa no dia, sem trocar a cada atualização da tela."""
    key = _plain(skill_name)
    key = ALIASES.get(key, key)
    persona = PERSONAS.get(key, GUARDIAN)
    lines = MISS.get(key, GUARDIAN_MISS) if key in PERSONAS else GUARDIAN_MISS
    return {"icon": persona["icon"], "name": persona["name"], "line": lines[seed % len(lines)]}


def _strip_label(text):
    """Tira o ícone da frente e o '(5/20)' do fim de um botão de missão."""
    text = re.sub(r"\s*\(\d+/\d+[^)]*\)\s*$", "", text or "")
    return re.sub(r"^[^\w]+", "", text, flags=re.UNICODE).strip()


WEEKDAY_SHORT = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


# ---------------------------------------------------------------------------
# o que responder
# ---------------------------------------------------------------------------

class BotBrain:
    """Recebe as mensagens do Telegram e devolve as respostas.

    `actions` é quem mexe no app de verdade (o Backend): complete(task_id, amount, ref)
    e undo(event_id). O resto é leitura do banco.
    """

    def __init__(self, db, actions, rng=None):
        self.db = db
        self.actions = actions
        self.rng = rng or random.Random()

    # ---- estado guardado nas configurações ----
    def _get_json(self, key, default):
        try:
            return json.loads(self.db.get_setting(key, "")) if self.db.get_setting(key, "") else default
        except ValueError:
            return default

    def _set_json(self, key, value):
        self.db.set_setting(key, json.dumps(value, ensure_ascii=False))

    def bound_chat(self):
        return self.db.get_setting("telegram_chat_id", "")

    # ---- entrada ----
    def handle_update(self, update, now=None):
        """Devolve (chat_id, [(texto, teclado), ...]) ou None se é pra ignorar."""
        msg = update.get("message") or {}
        chat = msg.get("chat") or {}
        chat_id = str(chat.get("id", ""))
        text = (msg.get("text") or "").strip()
        if not chat_id or chat.get("type", "private") != "private":
            return None
        bound = self.bound_chat()
        if not bound:
            if text.split("@")[0] != "/start":
                return None
            self.db.set_setting("telegram_chat_id", chat_id)
            return chat_id, self._welcome(first=True)
        if chat_id != bound:
            return None        # o bot é só do Miguel: qualquer outra pessoa é ignorada
        when = datetime.fromtimestamp(msg["date"]) if msg.get("date") else (now or datetime.now())
        if now is not None and when > now:
            when = now
        return chat_id, self.handle_text(text, when, now)

    def handle_text(self, text, when, now=None):
        cmd = text.split("@")[0].lower() if text.startswith("/") else ""
        pending = self.db.get_setting("telegram_pending", "")

        if cmd == "/start":
            return self._welcome()
        if text == BACK:
            self._clear_pending()
            return [("Voltando pro começo.", self.main_keyboard())]
        if cmd == "/hoje" or text == TODAY:
            self._clear_pending()
            return self.list_today(now)
        if cmd == "/chefe" or text == BOSS:
            return self.boss_status(now)
        if cmd == "/desfazer" or text == UNDO:
            self._clear_pending()
            return self.undo()

        if pending:
            amount = self._amount(text)
            if text == COMPLETE or amount is not None:
                self._clear_pending()
                return self.register(int(pending), None if text == COMPLETE else amount, when, now)

        skill = self._match_skill(text)
        if skill is not None:
            self._clear_pending()
            return self.list_skill(skill["id"], now)

        task_id = self._match_task(text)
        if task_id is not None:
            return self.pick_task(task_id, when, now)

        if cmd:
            return [("Esse comando eu não conheço. Use os botões aqui embaixo.", self.main_keyboard())]
        return [("Não entendi. Toque numa skill ou em Hoje pra ver o que falta.", self.main_keyboard())]

    # ---- teclados ----
    def main_keyboard(self):
        skills = [f"{s['icon']} {s['name']}" for s in self.db.skills()]
        rows = [skills[i:i + 2] for i in range(0, len(skills), 2)]
        rows.append([TODAY])
        rows.append([BOSS, UNDO])
        return self._keyboard(rows)

    @staticmethod
    def _keyboard(rows):
        return {"keyboard": [[{"text": t} for t in row] for row in rows if row],
                "resize_keyboard": True, "is_persistent": True}

    def _task_label(self, t):
        if t["target"]:
            return f"📈 {t['title']} ({t['progress']}/{t['target']})"
        return f"✅ {t['title']}"

    def _tasks_keyboard(self, tasks):
        labels = {}
        rows = []
        for t in tasks:
            label = self._task_label(t)
            if label in labels:
                label = f"{label} {t['skillIcon']}"
            labels[label] = t["id"]
            rows.append([label])
        self._set_json("telegram_buttons", labels)
        rows.append([BACK])
        return self._keyboard(rows)

    # ---- telas ----
    def _welcome(self, first=False):
        g = GUARDIAN
        hello = ("Pronto, o bot agora é só seu. Quem mandar mensagem daqui pra frente é ignorado."
                 if first else "Bem-vindo de volta a Pedravale.")
        text = (f"{g['icon']} {g['name']}: {hello}\n\n"
                "Toque numa skill pra ver o que falta dela, ou em Hoje pra ver tudo do dia. "
                "Tocar numa missão conclui. Se o PC estiver desligado, eu respondo quando o "
                "Level UP abrir, e a missão conta no horário em que você tocou (vale por 24 horas).")
        return [(text, self.main_keyboard())]

    def _pending_tasks(self, now=None, skill_id=None):
        tasks = [t for t in self.db.tasks(now) if not t["done"]]
        if skill_id is not None:
            tasks = [t for t in tasks if t["skillId"] == skill_id]
        today = [t for t in tasks if t["scheduledToday"]]
        off = [t for t in tasks if not t["scheduledToday"]]
        return today, off

    @staticmethod
    def _line(t):
        prog = f" · {t['progress']}/{t['target']} {t['unit']}".rstrip() if t["target"] else ""
        kind = {"daily": "diária", "weekly": "semanal", "once": "única"}.get(t["recurrence"], "")
        return f"• {t['title']}{prog} · {kind} · {t['xp']} XP"

    def list_skill(self, skill_id, now=None):
        skill = next((s for s in self.db.skills() if s["id"] == skill_id), None)
        if skill is None:
            return [("Essa skill não existe mais.", self.main_keyboard())]
        self.db.set_setting("telegram_context", f"skill:{skill_id}")
        today, off = self._pending_tasks(now, skill_id)
        p = persona_for(skill["name"])
        if not today and not off:
            return [(f"{p['icon']} {p['name']}: Nada faltando em {skill['name']}. "
                     "Pode descansar o braço.", self.main_keyboard())]
        lines = [f"{skill['icon']} {skill['name']} · nível {skill['level']}"]
        if today:
            lines.append(f"Falta{'m' if len(today) > 1 else ''} {len(today)}:")
            lines += [self._line(t) for t in today]
        if off:
            lines.append("")
            lines.append("💤 Fora do dia (vale se fizer):")
            lines += [self._line(t) for t in off]
        return [("\n".join(lines), self._tasks_keyboard(today + off))]

    def list_today(self, now=None):
        self.db.set_setting("telegram_context", "today")
        today, _off = self._pending_tasks(now)
        if not today:
            g = GUARDIAN
            return [(f"{g['icon']} {g['name']}: Dever cumprido! Não falta nada pra hoje.",
                     self.main_keyboard())]
        lines = [f"📋 Hoje · falta{'m' if len(today) > 1 else ''} {len(today)}"]
        last = None
        for t in sorted(today, key=lambda t: t["skillId"]):
            if t["skillId"] != last:
                lines.append(f"\n{t['skillIcon']} {t['skillName']}")
                last = t["skillId"]
            lines.append(self._line(t))
        ordered = sorted(today, key=lambda t: t["skillId"])
        return [("\n".join(lines), self._tasks_keyboard(ordered))]

    def _context_view(self, now=None):
        ctx = self.db.get_setting("telegram_context", "")
        if ctx.startswith("skill:"):
            try:
                return self.list_skill(int(ctx.split(":", 1)[1]), now)
            except ValueError:
                pass
        return self.list_today(now)

    def boss_status(self, now=None):
        b = self.db.boss(now)
        if not b:
            return [("Nenhum chefe por aqui agora.", self.main_keyboard())]
        if b["defeated"]:
            text = f"{b['icon']} {b['name']} já caiu nesta semana. Pedravale respira aliviada."
        else:
            semana = f" (semana {b['attempt']} de batalha)" if b["attempt"] > 1 else ""
            text = (f"{b['icon']} {b['name']}{semana}\n"
                    f"Vida: {b['hp']} de {b['maxHp']}\n"
                    f"Dano causado: {b['damage']}")
        m = self.db.minion(now)
        if m:
            if m["defeated"]:
                text += f"\n\n{m['icon']} {m['name']}, o capanga de hoje, já foi derrotado."
            else:
                text += (f"\n\n{m['icon']} Capanga de hoje: {m['name']}, "
                         f"{m['hp']} de {m['maxHp']} de vida. Derrotar rende {m['gold']} de ouro.")
                if m["heal"]:
                    text += f" Se fugir, cura {m['heal']} do chefe."
        return [(text, self.main_keyboard())]

    # ---- missões ----
    def _match_skill(self, text):
        for s in self.db.skills():
            if text == f"{s['icon']} {s['name']}" or _plain(text) == _plain(s["name"]):
                return s
        return None

    def _match_task(self, text):
        buttons = self._get_json("telegram_buttons", {})
        if text in buttons:
            row = self.db.get_task(int(buttons[text]))
            if row is not None and not row["archived"]:
                return int(buttons[text])
        name = _plain(_strip_label(text))
        if not name:
            return None
        for t in self.db.tasks():
            if _plain(t["title"]) == name:
                return t["id"]
        return None

    @staticmethod
    def _amount(text):
        m = re.match(r"^\s*(\d{1,5})\b", text or "")
        return int(m.group(1)) if m and int(m.group(1)) > 0 else None

    def _clear_pending(self):
        if self.db.get_setting("telegram_pending", ""):
            self.db.set_setting("telegram_pending", "")

    def _task_now(self, task_id, ref):
        return next((t for t in self.db.tasks(ref) if t["id"] == task_id), None)

    def pick_task(self, task_id, when, now=None):
        t = self._task_now(task_id, when)
        if t is None:
            return [("Essa missão não está mais na lista.", self.main_keyboard())]
        if t["done"]:
            return self._already_done(t) + self._context_view(now)
        if t["target"]:
            left = t["target"] - t["progress"]
            self.db.set_setting("telegram_pending", str(task_id))
            quick = [str(n) for n in (5, 10, 20) if n < left]
            rows = [quick] if quick else []
            rows += [[COMPLETE], [BACK]]
            unit = f" {t['unit']}" if t["unit"] else ""
            return [(f"📈 {t['title']}: {t['progress']}/{t['target']}{unit}.\n"
                     f"Quanto você fez? Toque num número, digite outro ou toque em Completei "
                     f"(faltam {left}{unit}).", self._keyboard(rows))]
        return self.register(task_id, None, when, now)

    def _already_done(self, t):
        when = {"daily": "hoje", "weekly": "nesta semana"}.get(t["recurrence"], "")
        return [(f"“{t['title']}” já estava feita{' ' + when if when else ''}.", None)]

    def register(self, task_id, amount, when, now=None):
        t = self._task_now(task_id, when)
        if t is None:
            return [("Essa missão não está mais na lista.", self.main_keyboard())]
        if t["done"]:
            return self._already_done(t) + self._context_view(now)
        out = self.actions.complete(task_id, amount, when)
        if not out:
            return self._already_done(t) + self._context_view(now)
        undo = self._get_json("telegram_undo", [])
        undo.append(out["event"]["eventId"])
        self._set_json("telegram_undo", undo[-UNDO_KEEP:])
        return [(self.describe(t, out, when, now), None)] + self._context_view(now)

    def describe(self, t, out, when, now=None):
        ev = out["event"]
        p = persona_for(t["skillName"])
        phrase = self.rng.choice(p["done"] if ev["completes"] else p["progress"])
        head = f"{p['icon']} {p['name']}: {phrase}"
        if ev["target"]:
            unit = f" {ev['unit']}" if ev["unit"] else ""
            what = f"✔️ {t['title']} ({ev['progress']}/{ev['target']}{unit})"
        else:
            what = f"✔️ {t['title']}"
        gains = [f"+{ev['xp']} XP", f"+{ev['gold']} 🪙"]
        if out.get("bossHit"):
            gains.append(f"{out['bossHit']} de dano no {out['bossName']}")
        lines = [head, what, " · ".join(gains)]
        today = (now or datetime.now()).date()
        if when.date() != today:
            lines.append(f"(contou pra {WEEKDAY_SHORT[when.weekday()]}, {when:%d/%m}, quando você tocou)")
        if out.get("minionBeaten"):
            m = out["minionBeaten"]
            lines.append(f"{m['icon']} {m['name']} derrotado! +{m['gold']} 🪙 no cofre")
        g = GUARDIAN
        for lv in out.get("levelups", []):
            if lv["kind"] == "skill":
                lines.append(f"{g['icon']} {g['name']}: {lv['icon']} {lv['name']} subiu pro nível {lv['level']}!")
            else:
                lines.append(f"{g['icon']} {g['name']}: 👑 Você chegou ao nível {lv['level']}! A vila inteira ouviu.")
        if out.get("bossWon"):
            lines.append(f"{g['icon']} {g['name']}: {out['bossIcon']} {out['bossName']} caiu! "
                         "Pedravale está a salvo nesta semana.")
        for u in out.get("unlocks", []):
            extra = f" · título novo: {u['title']}" if u.get("title") else ""
            lines.append(f"🏅 Conquista: {u['icon']} {u['name']} ({u['tier']}){extra}")
        return "\n".join(lines)

    def undo(self):
        stack = self._get_json("telegram_undo", [])
        while stack:
            event_id = stack.pop()
            result = self.actions.undo(event_id)
            self._set_json("telegram_undo", stack)
            if result.get("ok"):
                return [(f"↩️ Desfeito: “{result['title']}”. O XP, o ouro e o dano voltaram.",
                         self.main_keyboard())]
            if result.get("reason"):
                return [(result["reason"], self.main_keyboard())]
        return [("Não tem nada marcado pelo bot pra desfazer.", self.main_keyboard())]
