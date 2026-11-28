"""Relatório pro Claude (v1.21.0, janela de pouco histórico na v1.21.1).

Um arquivo Markdown com o retrato de como o jogo está indo: skills, cada missão
nas últimas 4 semanas, ritmo em dia útil e fim de semana, horários, diárias mais
puladas, XP por semana e chefes/capangas. O jogador anexa no chat (ou deixa o
Claude ler a pasta) quando quer sugestões de missões pra uma rotina nova.

Só lê o banco. Nunca muda nada.
"""

import os
import sys
from datetime import datetime, timedelta, date
from pathlib import Path

from . import __version__
from . import xp as xprules
from .db import (Database, fmt, midnight, monday_of, now, weekdays_label,
                 WEEKDAY_SHORT)

REPORT_NAME = "relatorio-claude.md"
WEEKS = 4                       # janela principal: as últimas 4 semanas inteiras
SHORT_HISTORY_DAYS = 7          # com menos que isso, a janela vai do primeiro XP até agora
PERIODS = [("madrugada", 0, 5), ("manhã", 5, 12), ("tarde", 12, 18), ("noite", 18, 24)]


# ---------- onde o arquivo fica ----------
def _windows_documents() -> Path | None:
    """A pasta Documentos de verdade no Windows. Pergunta pro sistema (pelo Qt), então
    acerta mesmo quando ela foi levada pro OneDrive ou pra outro disco."""
    try:
        from PySide6.QtCore import QStandardPaths
        loc = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    except Exception:
        return None
    return Path(loc) if loc else None


def documents_dir() -> Path:
    """A pasta Documentos. No Windows, a que o sistema informa. No Linux, a do
    user-dirs.dirs (Documentos em português)."""
    home = Path.home()
    if sys.platform == "win32":
        return _windows_documents() or home / "Documents"
    cfg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "user-dirs.dirs"
    try:
        for line in cfg.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("XDG_DOCUMENTS_DIR="):
                value = line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(home))
                if value and Path(value) != home:
                    return Path(value)
    except OSError:
        pass
    for name in ("Documentos", "Documents"):
        if (home / name).is_dir():
            return home / name
    return home / "Documentos"


def report_dir(db_path) -> Path | None:
    """Pasta do relatório. LEVELUP_REPORT_DIR troca a pasta. Banco padrão: Documentos/Level UP.
    Banco em outro lugar (testes, LEVELUP_DB): ao lado dele, pra nunca mexer na pasta real.
    Banco em memória: sem relatório."""
    custom = os.environ.get("LEVELUP_REPORT_DIR")
    if custom:
        return Path(custom)
    if str(db_path) == ":memory:":
        return None
    from .db import default_db_path
    if Path(db_path).resolve() == default_db_path().resolve():
        return documents_dir() / "Level UP"
    return Path(db_path).parent


def report_path(db_path) -> Path | None:
    d = report_dir(db_path)
    return d / REPORT_NAME if d else None


def write_report(db: Database, ref: datetime | None = None) -> Path | None:
    """Gera e grava o relatório. Grava num arquivo temporário e troca de uma vez,
    pra nunca ficar um arquivo pela metade. Devolve o caminho (ou None sem pasta)."""
    path = report_path(db.path)
    if path is None:
        return None
    text = build_report(db, ref)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


# ---------- ajudantes ----------
def _dt(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")


def _d(day) -> str:
    return day.strftime("%d/%m")


def _pct(a, b) -> str:
    return f"{round(a * 100 / b)}%" if b else "-"


def _n(n: int, one: str, many: str) -> str:
    """Número com a palavra no singular ou no plural: 1 dia, 2 dias."""
    return f"{n} {one if n == 1 else many}"


def _ago(days: int) -> str:
    return "hoje" if days == 0 else "ontem" if days == 1 else f"há {days} dias"


def _period_of(hour: int) -> int:
    for i, (_, a, b) in enumerate(PERIODS):
        if a <= hour < b:
            return i
    return 0


def _periods_text(counts) -> str:
    total = sum(counts)
    if not total:
        return ""
    parts = [(c, PERIODS[i][0]) for i, c in enumerate(counts) if c]
    parts.sort(key=lambda x: -x[0])
    return ", ".join(f"{name} {_pct(c, total)}" for c, name in parts)


def _weekday_text(counts) -> str:
    return " · ".join(f"{WEEKDAY_SHORT[i]} {counts[i]}" for i in range(7))


# ---------- o relatório ----------
def build_report(db: Database, ref: datetime | None = None) -> str:
    """Com pelo menos 7 dias de histórico, a janela principal são as últimas 4 semanas
    inteiras (seg a dom) e a semana atual aparece à parte. Com menos que isso, a janela
    vai do primeiro XP até agora (opção B, decidida pelo Miguel em 27/11/2026).

    Em qualquer caso, "cumprida" conta só dias inteiros: o dia de hoje aparece à parte
    ("hoje: feita / ainda não"), pra um dia que ainda não acabou não contar como pulado."""
    ref = ref or now()
    today = midnight(ref)
    this_monday = monday_of(today)
    conn = db.conn
    sched = db._schedules()
    S = fmt

    first = conn.execute("SELECT MIN(created_at) AS m FROM xp_events WHERE created_at <= ?",
                         (S(ref),)).fetchone()["m"]
    first_day = midnight(_dt(first)) if first else None
    hist_days = (today - first_day).days + 1 if first_day else 0
    short = hist_days < SHORT_HISTORY_DAYS

    if short:
        start = first_day or today
        end = today                       # dias inteiros: do primeiro XP até ontem
        ev_end = ref + timedelta(seconds=1)   # registros: até agora, hoje incluído
        prev_start = None
    else:
        start = this_monday - timedelta(weeks=WEEKS)
        end = this_monday                 # até domingo passado
        ev_end = end
        prev_start = start - timedelta(weeks=WEEKS)
    full_days = [(start + timedelta(days=i)).date() for i in range((end - start).days)]

    profile = db.profile()
    skills = db.skills()
    review = db.skill_review(ref)
    name = profile.get("name") or "Jogador"

    events = conn.execute(
        "SELECT * FROM xp_events WHERE created_at >= ? AND created_at < ? ORDER BY created_at, id",
        (S(prev_start or start), S(ref + timedelta(seconds=1)))).fetchall()
    win = [e for e in events if S(start) <= e["created_at"] < S(ev_end)]
    prev = [e for e in events if prev_start and e["created_at"] < S(start)]
    week_now = [e for e in events if e["created_at"] >= S(this_monday)]

    out = []
    w = out.append

    # ---------- cabeçalho ----------
    w("# Level UP: relatório pro Claude")
    w("")
    w(f"Gerado em {ref.strftime('%d/%m/%Y às %H:%M')} pelo Level UP v{__version__}. "
      f"Jogador: {name}.")
    if not first_day:
        w(f"**Ainda sem XP registrado.** As missões aparecem abaixo, mas ainda não dá pra ver "
          f"rotina nenhuma. O relatório passa a usar as últimas {WEEKS} semanas inteiras "
          f"depois de {SHORT_HISTORY_DAYS} dias de uso.")
    elif short:
        w(f"**Pouco histórico: {_n(hist_days, 'dia', 'dias')} de dados** (desde "
          f"{first_day.strftime('%d/%m/%Y')}, hoje incluído). Até completar {SHORT_HISTORY_DAYS} dias, "
          f"o relatório usa tudo desde o primeiro XP até agora, em vez das {WEEKS} semanas inteiras. "
          "Os números ainda dizem pouco sobre a rotina.")
    else:
        w(f"Histórico: {_n(hist_days, 'dia', 'dias')} de dados (desde {first_day.strftime('%d/%m/%Y')}).")
        w(f"Janela principal: as últimas {WEEKS} semanas inteiras, de {_d(start)} "
          f"a {_d(end - timedelta(days=1))} (segunda a domingo). "
          f"A semana atual (desde {_d(this_monday)}) aparece separada, porque ainda não acabou.")
    w("")
    w("## Como ler (pro Claude)")
    w("")
    w(f"Este arquivo é o retrato de como o {name} está jogando o Level UP, o app de "
      "produtividade gamificada dele. Serve pra você sugerir missões que caibam na rotina "
      "dele. Você não muda nada no app: sugira em texto e ele aplica pelo formulário de missão.")
    w("")
    w("Regras do jogo que importam pras sugestões:")
    w("- Tipos de missão: Diária (com dias da semana escolhidos), Semanal (reseta na segunda) e Única")
    w("- XP por dificuldade: Fácil 10, Médio 25, Difícil 50, Épico 100. Ouro é metade do XP")
    w("- Cada missão tem uma skill principal (XP inteiro) e skills extras opcionais (metade do XP)")
    w("- Missão com meta (ex: 20 páginas) é registrada em partes e dá XP proporcional")
    w("- Diária fora do dia dela ainda pode ser feita e vale normal. Ela só conta como pulada nos dias dela")
    w("- Todo XP dá dano no chefe da semana. De segunda a sexta tem um capanga por dia: "
      "se o XP do dia não derrotar ele, ele foge à meia-noite e cura o chefe")
    w("- Skills amplas funcionam como categorias. Só vale ter skill com pelo menos uma missão recorrente")
    w("")
    w("Como devolver as sugestões: separe em **manter**, **ajustar**, **trocar** e **nova**, "
      "e escreva cada missão com os campos do formulário, nesta ordem: o que vai fazer (título), "
      "skill principal, skills extras, dificuldade, frequência (Diária com os dias, Semanal ou Única) "
      "e meta com unidade (se tiver).")
    w("")

    # ---------- personagem ----------
    active_days = {e["created_at"][:10] for e in win if e["xp"] > 0}
    win_xp = sum(e["xp"] for e in win)
    w("## Personagem")
    w("")
    w(f"- Nível geral {profile['level']} ({profile.get('levelTitle', '')}), "
      f"{db.total_xp()} XP no total, título equipado: {profile.get('title') or '-'}")
    if short:
        if first_day:
            w(f"- Desde o primeiro XP: {win_xp} XP, com XP em {len(active_days)} de "
              f"{_n(hist_days, 'dia', 'dias')} (hoje incluído)")
    else:
        prev_xp = sum(e["xp"] for e in prev)
        w(f"- Últimas {WEEKS} semanas: {win_xp} XP, com XP em {len(active_days)} de "
          f"{_n(len(full_days), 'dia', 'dias')}. As {WEEKS} semanas antes dessas: {prev_xp} XP")
        w(f"- Semana atual até agora: {sum(e['xp'] for e in week_now)} XP")
    listening = [e for e in win if e["task_id"] is None and e["title"].startswith("🎧")]
    if listening:
        w(f"- Escuta no Bardo UP (app de inglês, vira XP em Mente sozinho): "
          f"{_n(len(listening), 'texto', 'textos')}, {sum(e['xp'] for e in listening)} XP "
          + ("desde o primeiro XP" if short else f"nas últimas {WEEKS} semanas"))
    w("")

    # ---------- skills ----------
    skill_xp, skill_prev = {}, {}
    for r in conn.execute(
            "SELECT es.skill_id, e.created_at, es.xp FROM xp_event_skills es "
            "JOIN xp_events e ON e.id = es.event_id WHERE e.created_at >= ? AND e.created_at < ?",
            (S(prev_start or start), S(ev_end))):
        bucket = skill_xp if r["created_at"] >= S(start) else skill_prev
        bucket[r["skill_id"]] = bucket.get(r["skill_id"], 0) + r["xp"]
    w("## Skills")
    w("")
    if short:
        w("| Skill | Nível | XP desde o primeiro XP | Tendência (14 dias) | Último XP | Alerta |")
        w("|---|---|---|---|---|---|")
    else:
        w(f"| Skill | Nível | XP nas {WEEKS} semanas | {WEEKS} semanas antes | Tendência (14 dias) | Último XP | Alerta |")
        w("|---|---|---|---|---|---|---|")
    for s in skills:
        rv = review.get(s["id"], {})
        alert = ("Enferrujando: " + rv.get("reason", "")) if rv.get("badge") else ""
        if rv and not rv.get("hasMissions"):
            alert = "sem missões ligadas"
        cols = [f"{s['icon']} {s['name']}", str(s["level"]), str(skill_xp.get(s["id"], 0))]
        if not short:
            cols.append(str(skill_prev.get(s["id"], 0)))
        cols += [rv.get("trendLabel") or "-", rv.get("lastLabel") or "ainda sem XP", alert or "-"]
        w("| " + " | ".join(cols) + " |")
    w("")

    # ---------- missões ----------
    tasks = conn.execute(
        "SELECT t.*, s.name AS skill_name, s.icon AS skill_icon FROM tasks t "
        "JOIN skills s ON s.id = t.skill_id WHERE t.archived = 0 AND s.archived = 0 "
        "ORDER BY s.id, CASE t.recurrence WHEN 'daily' THEN 0 WHEN 'weekly' THEN 1 ELSE 2 END, t.id"
    ).fetchall()
    by_task = {}
    for e in events:
        if e["task_id"] is not None:
            by_task.setdefault(e["task_id"], []).append(e)
    skipped = []
    full_set = set(full_days)
    today_d = today.date()

    if short:
        w("## Missões ativas (desde o primeiro XP)")
        w("")
        w("Cumprida = dias inteiros (até ontem) em que a missão foi concluída, contando só os dias "
          "em que ela valia e só depois de ser criada. Hoje aparece à parte. Dias da semana e "
          "horário contam todas as conclusões desde o primeiro XP, hoje incluído.")
    else:
        w(f"## Missões ativas (últimas {WEEKS} semanas)")
        w("")
        w("Cumprida = dias (ou semanas) em que a missão foi concluída, contando só os dias em que ela "
          "valia e só depois de ser criada. Dias da semana e horário contam as conclusões das "
          f"{WEEKS} semanas. Na semana atual, hoje aparece à parte.")
    current_skill = None
    for t in tasks:
        if t["skill_id"] != current_skill:
            current_skill = t["skill_id"]
            w("")
            w(f"### {t['skill_icon']} {t['skill_name']}")
            w("")
        evs = by_task.get(t["id"], [])
        in_win = [e for e in evs if S(start) <= e["created_at"] < S(ev_end)]
        done_evs = [e for e in in_win if e["completes"]]
        label, _xp = xprules.DIFFICULTIES.get(t["difficulty"], xprules.DIFFICULTIES["medium"])
        rec = t["recurrence"]
        if rec == "daily":
            days_label = weekdays_label(t["weekdays"])
            freq = "Diária" if days_label == "Diária" else f"Diária ({days_label})"
        else:
            freq = xprules.RECURRENCES.get(rec, rec)
        extras = [r["name"] for r in conn.execute(
            "SELECT s.name FROM task_extra_skills x JOIN skills s ON s.id = x.skill_id "
            "WHERE x.task_id = ? AND s.archived = 0", (t["id"],))]
        bits = [freq, label]
        if t["target"] > 0:
            bits.append(f"meta {t['target']} {t['unit']}".strip())
        if extras:
            bits.append("extras: " + ", ".join(extras))
        created = _dt(t["created_at"]).date()
        age = (today_d - created).days
        created_txt = f"criada em {created.strftime('%d/%m/%Y')}"
        if age < WEEKS * 7:
            created_txt += f" ({_ago(age)})"
        bits.append(created_txt)
        w(f"- **{t['title']}** · " + " · ".join(bits))

        all_done_days = {_dt(e["created_at"]).date() for e in evs if e["completes"]}
        done_days = {_dt(e["created_at"]).date() for e in done_evs}
        if rec == "daily":
            hist = sched.get(t["id"])
            required = [d for d in full_days if db._daily_required(t, d, all_done_days, hist)]
            on_day = len(done_days & set(required))
            off_day = len((done_days & full_set) - set(required))
            if required:
                until = " até ontem" if short else ""
                line = (f"cumprida {on_day} de {_n(len(required), 'dia', 'dias')}{until} "
                        f"({_pct(on_day, len(required))})")
                if off_day:
                    line += f", mais {_n(off_day, 'vez', 'vezes')} fora do dia"
                if on_day < len(required):
                    skipped.append((on_day / len(required), t["title"], on_day, len(required)))
                w(f"  - {line}")
            elif short and full_days:
                w("  - nova, ainda sem dia inteiro valendo (só conta hoje)")
            elif short:
                pass                       # primeiro dia: o aviso do topo já explica
            else:
                w(f"  - nova, ainda sem dia valendo nas {WEEKS} semanas (veja a semana atual)")
        elif rec == "weekly":
            created_monday = monday_of(_dt(t["created_at"]))
            done_weeks = {monday_of(datetime.combine(d, datetime.min.time())) for d in all_done_days}
            if short:
                m = monday_of(start)
                while m < this_monday:
                    if created_monday <= m:
                        w(f"  - semana de {_d(m)} (incompleta, começou no meio): "
                          + ("feita" if m in done_weeks else "não feita"))
                    m += timedelta(weeks=1)
            else:
                weeks = [start + timedelta(weeks=i) for i in range(WEEKS)]
                valid = [m for m in weeks if created_monday <= m]
                if valid:
                    n = len([m for m in valid if m in done_weeks])
                    w(f"  - cumprida {n} de {_n(len(valid), 'semana', 'semanas')}")
                else:
                    w(f"  - nova, ainda sem semana inteira nas {WEEKS} semanas (veja a semana atual)")
        else:
            st = db._status(t, ref)
            if t["target"] > 0:
                w(f"  - {'concluída' if st['done'] else 'pendente'}, "
                  f"{st['progress']}/{t['target']} {t['unit']}".rstrip())
            else:
                w("  - concluída" if st["done"] else "  - pendente")

        partial = [e for e in in_win if not e["completes"]]
        if partial:
            w(f"  - {_n(len(partial), 'registro parcial', 'registros parciais')} da meta "
              + ("desde o primeiro XP" if short else f"nas {WEEKS} semanas"))
        if done_evs:
            wd = [0] * 7
            per = [0] * len(PERIODS)
            for e in done_evs:
                dt_ = _dt(e["created_at"])
                wd[dt_.weekday()] += 1
                per[_period_of(dt_.hour)] += 1
            w(f"  - dias em que fez: {_weekday_text(wd)}")
            w(f"  - horário: {_periods_text(per)}")

        # semana atual (dias inteiros) e hoje
        if rec == "daily":
            hist = sched.get(t["id"])
            done_today = today_d in all_done_days
            valid_today = db._daily_required(t, today_d, all_done_days, hist)
            today_txt = ("feita" if done_today and valid_today
                         else "feita fora do dia" if done_today
                         else "ainda não" if valid_today
                         else "fora do dia")
            if not short:
                past = [(this_monday + timedelta(days=i)).date() for i in range((today - this_monday).days)]
                req = [d for d in past if db._daily_required(t, d, all_done_days, hist)]
                if req:
                    n = len(all_done_days & set(req))
                    w(f"  - semana atual: {n} de {_n(len(req), 'dia', 'dias')} até ontem")
            w(f"  - hoje: {today_txt}")
        elif rec == "weekly":
            w(f"  - semana atual: {'feita' if this_monday in done_weeks else 'ainda não'}")
        last = evs[-1]["created_at"] if evs else conn.execute(
            "SELECT MAX(created_at) AS m FROM xp_events WHERE task_id = ? AND created_at <= ?",
            (t["id"], S(ref))).fetchone()["m"]
        if last and rec == "daily" and _dt(last).date() == today_d:
            pass                           # "hoje: feita" já diz isso
        elif last:
            ago = (today_d - _dt(last).date()).days
            w("  - última vez: " + (_ago(ago) if ago < 2 else f"{_ago(ago)} ({_dt(last).strftime('%d/%m')})"))
        else:
            w("  - nunca registrada")
    if not tasks:
        w("")
        w("Nenhuma missão ativa.")
    w("")

    # ---------- ritmo ----------
    by_day = {}
    for e in win:
        by_day[e["created_at"][:10]] = by_day.get(e["created_at"][:10], 0) + e["xp"]
    weekdays = [d for d in full_days if d.weekday() < 5]
    weekend = [d for d in full_days if d.weekday() >= 5]

    def avg(days):
        return round(sum(by_day.get(d.isoformat(), 0) for d in days) / len(days)) if days else 0

    def active(days):
        return sum(1 for d in days if by_day.get(d.isoformat(), 0) > 0)

    per_wk = [0] * len(PERIODS)
    per_we = [0] * len(PERIODS)
    wd_xp = [0] * 7
    for e in win:
        dt_ = _dt(e["created_at"])
        wd_xp[dt_.weekday()] += e["xp"]
        (per_wk if dt_.weekday() < 5 else per_we)[_period_of(dt_.hour)] += e["xp"]
    w("## Ritmo (desde o primeiro XP)" if short else f"## Ritmo (últimas {WEEKS} semanas)")
    w("")
    if weekdays:
        w(f"- Dia útil (seg a sex): {avg(weekdays)} XP por dia, com XP em {active(weekdays)} de "
          f"{_n(len(weekdays), 'dia', 'dias')}")
    if weekend:
        w(f"- Fim de semana: {avg(weekend)} XP por dia, com XP em {active(weekend)} de "
          f"{_n(len(weekend), 'dia', 'dias')}")
    if not full_days:
        w("- Ainda não tem nenhum dia inteiro de dados (hoje não acabou), então não dá pra tirar média")
    elif short:
        w("- As médias contam só dias inteiros (até ontem)")
    w(f"- XP por dia da semana: {_weekday_text(wd_xp)}")
    w(f"- Horário em dia útil: {_periods_text(per_wk) or 'sem XP'}")
    w(f"- Horário no fim de semana: {_periods_text(per_we) or 'sem XP'}")
    w("- Faixas: madrugada 0h a 5h, manhã 5h a 12h, tarde 12h a 18h, noite 18h a 24h. "
      "A hora é a do registro no app (ou da mensagem no bot do Telegram)")
    w("")

    # ---------- mais puladas ----------
    w("## Diárias mais puladas")
    w("")
    skipped.sort(key=lambda x: (x[0], -x[3]))
    if skipped:
        for _, title, done, possible in skipped[:5]:
            w(f"- {title}: {done} de {_n(possible, 'dia', 'dias')}")
    elif not full_days:
        w("- Ainda sem dia inteiro pra contar")
    else:
        w("- Nenhuma diária pulada " + ("até ontem" if short else "na janela"))
    w("")

    # ---------- semanas ----------
    w("## XP por semana")
    w("")
    first_monday = monday_of(first_day) if first_day else this_monday
    for i in range(8, 0, -1):
        m = this_monday - timedelta(weeks=i)
        if m < first_monday:
            continue                      # antes do primeiro XP: não tem o que mostrar
        w(f"- Semana de {_d(m)}: {db._week_xp(m)} XP")
    w(f"- Semana atual ({_d(this_monday)}, em andamento): {sum(e['xp'] for e in week_now)} XP")
    w("")

    # ---------- chefes e capangas ----------
    w("## Chefe e capangas")
    w("")
    b = db.boss(ref)
    if b:
        state = "derrotado" if b["defeated"] else f"{b['hp']} de {b['maxHp']} de vida"
        w(f"- Chefe atual: {b['icon']} {b['name']} ({b['categoryLabel']}), semana {b['attempt']} "
          f"de batalha, {state}")
    mn = db.minion(ref)
    if mn:
        state = "derrotado" if mn["defeated"] else f"{mn['hp']} de {mn['maxHp']} de vida"
        w(f"- Capanga de hoje: {mn['icon']} {mn['name']}, {state}")
    logs = conn.execute(
        "SELECT l.week, l.max_hp, l.damage, l.defeated, b.name FROM boss_log l "
        "JOIN bosses b ON b.id = l.boss_id WHERE l.week >= ? AND l.week < ? ORDER BY l.week",
        (S(monday_of(start)), S(this_monday))).fetchall()
    for r in logs:
        res = ("derrotado" if r["defeated"]
               else f"sobreviveu ({min(r['damage'], r['max_hp'])} de {r['max_hp']} de dano)")
        w(f"- Semana de {_dt(r['week']).strftime('%d/%m')}: {r['name']}, {res}")
    mins = conn.execute(
        "SELECT defeated_at, fled_at, heal FROM minions WHERE day >= ? AND day < ?",
        (start.date().isoformat(), today_d.isoformat())).fetchall()
    if mins:
        beat = sum(1 for m in mins if m["defeated_at"])
        fled = sum(1 for m in mins if m["fled_at"] and not m["defeated_at"])
        heal = sum(m["heal"] for m in mins)
        when = "desde o primeiro XP, sem contar hoje" if short else f"desde {_d(start)}, sem contar hoje"
        w(f"- Capangas {when}: {beat} de {len(mins)} derrotados; "
          f"{_n(fled, 'fugiu', 'fugiram')}, curando {heal} de vida dos chefes")
    if not b and not mn and not logs and not mins:
        w("- Sem batalhas registradas")
    w("")
    return "\n".join(out)
