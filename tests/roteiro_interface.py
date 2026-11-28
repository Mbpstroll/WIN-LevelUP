"""Roteiro que usa o app como uma pessoa: clica, digita e usa atalhos.

Roda sozinho (python tests/roteiro_interface.py) ou pelo test_interface.py.
Imprime "ROTEIRO OK" no fim, ou a lista de problemas encontrados.
"""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, QTimer, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from levelup.backend import Backend
from levelup.db import Database

avisos, problemas = [], []
qInstallMessageHandler(lambda t, c, m: avisos.append(m))
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)   # no Windows o banco pode estar preso ao sair
db = Database(Path(tmp.name) / "levelup.db")
be = Backend(db, parent=app)
eng = QQmlApplicationEngine()
eng.rootContext().setContextProperty("backend", be)
eng.load(str(ROOT / "qml" / "Main.qml"))
win = eng.rootObjects()[0]
SHOTS = os.environ.get("ROTEIRO_PRINTS")   # pasta pra salvar prints (opcional)


# ---------- ajudantes ----------
def itens(raiz=None):
    raiz = raiz or win.contentItem()
    pilha = [raiz]
    while pilha:
        it = pilha.pop()
        yield it
        pilha.extend(it.childItems())


def visivel(it):
    while it is not None:
        if not it.isVisible() or it.opacity() == 0:
            return False
        it = it.parentItem()
    return True


def achar(classe, **props):
    for it in itens():
        if not it.metaObject().className().startswith(classe) or not visivel(it):
            continue
        if all(str(it.property(k)) == str(v) for k, v in props.items()):
            return it
    return None


def mostrar(it):
    """Rola a lista até o item aparecer, como a pessoa faria com a rodinha do mouse."""
    pai = it.parentItem()
    while pai is not None and not pai.metaObject().className().startswith("QQuickFlickable"):
        pai = pai.parentItem()
    if pai is None:
        return
    y = it.mapToItem(pai.property("contentItem"), QPointF(0, 0)).y()
    alvo = max(0.0, min(y - 40, pai.property("contentHeight") - pai.height()))
    pai.setProperty("contentY", alvo)
    QTest.qWait(150)


def passar_mouse(it, y=20):
    mostrar(it)
    QTest.mouseMove(win, it.mapToScene(QPointF(it.width() / 2, y)).toPoint())
    QTest.qWait(300)


def clicar(it):
    p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2)).toPoint()
    QTest.mouseMove(win, p)
    QTest.qWait(60)
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, p)
    QTest.qWait(250)          # ritmo de gente: dá tempo da tela se rearrumar


def digitar(texto):
    alvo = win.activeFocusItem()
    for ch in texto:
        for tipo in (QEvent.KeyPress, QEvent.KeyRelease):
            QGuiApplication.sendEvent(alvo, QKeyEvent(tipo, 0, Qt.NoModifier, ch))
    app.processEvents()


def tecla(key, mod=Qt.NoModifier):
    QTest.keyClick(win, key, mod)
    app.processEvents()


def esperar(ms=250):
    QTest.qWait(ms)


def checar(cond, msg):
    if not cond:
        problemas.append(msg)


def dialogo(nome):
    return win.findChild(QObject, nome)


def missao(titulo):
    return next((t for t in be.tasks if t["title"] == titulo), None)


def foto(nome):
    if SHOTS:
        win.grabWindow().save(str(Path(SHOTS) / f"{nome}.png"))


# ---------- diária só em alguns dias (v1.13.0) ----------
def dias_da_semana():
    import datetime as _dt
    amanha = (_dt.date.today().weekday() + 1) % 7          # 0 = segunda
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar()
    tecla(Qt.Key_N, Qt.ControlModifier)
    esperar()
    td = dialogo("taskDialog")
    digitar("Aula de dança")
    salvar = achar("GameButton", text="Salvar")
    def chip_do_dia(i):
        return next((it for it in itens() if it.objectName() == f"dia{i}"), None)
    chips = [chip_do_dia(i) for i in range(7)]
    checar(all(c is not None and visivel(c) for c in chips), "os dias da semana não aparecem na diária")
    for c in chips:                                          # desmarca todos
        mostrar(c)
        clicar(c)
    checar(not salvar.isEnabled(), "Salvar habilitado sem nenhum dia marcado")
    checar(bool([it for it in itens(td.property("contentItem")) if it.metaObject().className() == "QQuickText"
                 and it.property("text") == "Marque pelo menos um dia." and visivel(it)]),
           "sem aviso quando nenhum dia está marcado")
    clicar(chips[amanha])                                    # só amanhã
    checar(salvar.isEnabled(), "Salvar não habilitou com um dia marcado")
    clicar(achar("ChoiceChip", label="Semanal"))
    checar(not visivel(chips[0]), "os dias aparecem numa missão semanal")
    clicar(achar("ChoiceChip", label="Diária"))
    foto("30-dias-da-semana")
    mostrar(salvar)
    clicar(salvar)
    esperar()
    t = missao("Aula de dança")
    checar(t is not None and t["weekdays"] == 1 << amanha, f"dias salvos errados: {t and t['weekdays']}")
    checar(t is not None and not t["scheduledToday"] and t["backLabel"] == "volta amanhã",
           "a missão de amanhã não ficou fora do dia")

    # vai pra "Fora do dia", que começa minimizada
    def linha_dela():
        return next((it for it in itens() if it.metaObject().className().startswith("TaskRow")
                     and it.property("task") and it.property("task")["title"] == "Aula de dança"), None)
    linha = linha_dela()
    checar(linha is not None and not visivel(linha), "Fora do dia não começou minimizada")
    cab = next((it for it in itens() if it.metaObject().className() == "QQuickText"
                and it.property("text") == "FORA DO DIA"), None)
    checar(cab is not None, "seção Fora do dia não apareceu")
    if cab and linha:
        mostrar(cab)
        clicar(cab)
        esperar(300)
        checar(visivel(linha_dela()), "clicar no cabeçalho não abriu Fora do dia")
        volta = [it for it in itens(linha_dela()) if it.objectName() == "backLabel" and visivel(it)]
        checar(volta and volta[0].property("text") == "volta amanhã", "linha não mostra quando a missão volta")
        foto("31-fora-do-dia")
        # dá pra fazer mesmo fora do dia
        xp0 = db.total_xp()
        mostrar(linha_dela())
        areas = [it for it in itens(linha_dela()) if it.metaObject().className().startswith("QQuickMouseArea")
                 and visivel(it) and it.mapToItem(linha_dela(), QPointF(0, 0)).x() < 80]
        clicar(min(areas, key=lambda it: it.width()))
        esperar(400)
        checar(db.total_xp() > xp0, "concluir fora do dia não deu XP")
        checar(missao("Aula de dança")["done"], "missão fora do dia não ficou concluída")
        # o app lembra que a seção ficou aberta
        checar("offday:open" in be.property("collapsedSections"), "app não lembrou que Fora do dia ficou aberta")
        cab = next(it for it in itens() if it.metaObject().className() == "QQuickText"
                   and it.property("text") == "FORA DO DIA")
        mostrar(cab)
        clicar(cab)                                          # minimiza de novo
        esperar(300)
        checar("offday:open" not in be.property("collapsedSections"), "não deu pra minimizar Fora do dia de novo")

    # editar mostra os dias salvos
    td.openEdit(missao("Aula de dança"))
    esperar()
    checar(all(bool(chips[i].property("selected")) == (i == amanha) for i in range(7)),
           "editar não mostrou os dias salvos")
    td.close()
    esperar()


# ---------- bestiário (v1.14.0) ----------
def bestiario():
    atual = db.boss()["key"]
    bd = dialogo("bestiaryDialog")
    # pela Vila
    tecla(Qt.Key_2, Qt.ControlModifier)
    esperar(400)
    botao = next((it for it in itens() if it.metaObject().className().startswith("PillButton")
                  and "Bestiário" in str(it.property("label")) and visivel(it)), None)
    checar(botao is not None, "botão Bestiário não aparece na Vila")
    if botao is None:
        return
    clicar(botao)
    esperar(400)
    checar(bd.property("opened"), "botão da Vila não abriu o Bestiário")
    checar(bd.property("selectedKey") == atual, "Bestiário não abriu na ficha do chefe atual")
    checar(bd.property("groupKey") == "all", "pela Vila o Bestiário não abriu em Todos os inimigos")
    nome = next((it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryName"), None)
    checar(nome is not None and nome.property("text") == db.boss()["name"],
           f"ficha não mostra o chefe atual ({nome and nome.property('text')!r} != {db.boss()['name']!r})")
    todos = next((it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryTab_all"), None)
    checar(todos is not None and "Todos os inimigos" == todos.property("label"), "falta a aba Todos os inimigos")
    cards = [it for it in itens(bd.property("contentItem")) if it.objectName().startswith("bestiaryCard_") and visivel(it)]
    total_todos = next(g for g in db.bestiary()["groups"] if g["key"] == "all")["total"]
    checar(len(cards) == total_todos, f"Todos os inimigos mostra {len(cards)} de {total_todos}")
    checar(any(it.objectName().startswith("bestiaryCard_goblin_") for it in cards),
           "Todos os inimigos não mostra os capangas")
    # clicar no último da grade rola até a ficha
    rolagem = next((it for it in itens(bd.property("contentItem"))
                    if it.metaObject().className().startswith("QQuickFlickable")), None)
    ultimo = next((it for it in cards if it.objectName() == "bestiaryCard_lorde"), None)
    if ultimo and rolagem:
        mostrar(ultimo)
        clicar(ultimo)
        esperar(300)
        ficha = next(it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryDetail")
        topo = ficha.mapToItem(rolagem, QPointF(0, 0)).y()
        checar(topo >= -1 and topo + ficha.height() <= rolagem.height() + 1,
               "clicar num monstro não rolou até a ficha dele")
        foto("42-bestiario-todos")
    foto("40-bestiario-vila")
    # troca de aba e abre a ficha do Lorde
    aba = next((it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryTab_lord"), None)
    checar(aba is not None, "aba Lorde e capitães não existe")
    if aba:
        mostrar(aba)
        clicar(aba)
        checar(bd.property("groupKey") == "lord", "clicar na aba não trocou de grupo")
        card = next((it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryCard_lorde"), None)
        checar(card is not None, "card do Lorde não aparece")
        if card:
            mostrar(card)
            clicar(card)
            nome = next(it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryName")
            checar(nome.property("text") == "Lorde Cinzento", "clicar no card não abriu a ficha do Lorde")
            foto("41-bestiario-lorde")
    tecla(Qt.Key_Escape)
    esperar()
    checar(not bd.property("opened"), "Esc não fechou o Bestiário")
    # pelo card do chefe, na tela de Missões
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar(400)
    area = next((it for it in itens() if it.objectName() == "bossCardMouse" and visivel(it)), None)
    checar(area is not None, "card do chefe não é clicável")
    if area:
        mostrar(area)
        clicar(area)
        esperar(400)
        checar(bd.property("opened") and bd.property("selectedKey") == atual,
               "clicar no card do chefe não abriu o Bestiário na ficha dele")
        bd.close()
        esperar()


# ---------- capanga do dia ----------
def capangas():
    from datetime import datetime as _dt
    hoje = _dt.now()
    if db.minion() == {}:
        # fim de semana não tem capanga: cria um à mão só pra testar a tela
        cur = db.current_boss_row()
        db.conn.execute("INSERT OR IGNORE INTO minions(day, boss_id, key, name, icon, max_hp) "
                        "VALUES(?, ?, 'goblin_batedor', 'Goblin Batedor', '🥾', 40)",
                        (hoje.strftime("%Y-%m-%d"), cur["id"]))
        db.conn.commit()
    be.refresh()
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar(400)
    m = db.minion()
    card = next((it for it in itens() if it.objectName() == "minionCard"), None)
    checar(card is not None and visivel(card), "o card do capanga não aparece na tela de Missões")
    if card is None:
        return
    vida = next((it for it in itens(card) if it.objectName() == "minionHpText"), None)
    esperado = "DERROTADO" if m["defeated"] else f"{m['hp']} / {m['maxHp']} HP"
    checar(vida is not None and vida.property("text") == esperado,
           f"vida do capanga errada na tela ({vida and vida.property('text')!r} != {esperado!r})")
    # se ainda está vivo, uma missão dá dano nele
    if not m["defeated"]:
        pendente = next((t for t in db.tasks() if not t["done"] and t["target"] == 0), None)
        if pendente:
            be.completeTask(pendente["id"])
            esperar(400)
            depois = db.minion()
            checar(depois["defeated"] or depois["hp"] < m["hp"], "a missão não deu dano no capanga")
            esperado = "DERROTADO" if depois["defeated"] else f"{depois['hp']} / {depois['maxHp']} HP"
            checar(vida.property("text") == esperado, "a barra do capanga não atualizou depois da missão")
            m = depois
    foto("50-capanga")
    # clicar no card abre o Bestiário na ficha dele, na aba Capangas
    bd = dialogo("bestiaryDialog")
    area = next((it for it in itens(card) if it.objectName() == "minionCardMouse"), None)
    if area:
        mostrar(area)
        clicar(area)
        esperar(400)
        checar(bd.property("opened") and bd.property("groupKey") == "minions"
               and bd.property("selectedKey") == m["key"],
               "clicar no capanga não abriu o Bestiário na ficha dele")
        nome = next((it for it in itens(bd.property("contentItem")) if it.objectName() == "bestiaryName"), None)
        checar(nome is not None and nome.property("text") == m["name"], "ficha do capanga com o nome errado")
        foto("51-bestiario-capanga")
        bd.close()
        esperar()


# ---------- janela pequena (900 x 520, o mínimo da versão Windows) ----------
ALTURA_MIN = 520
def dentro(it, raiz, folga=1):
    """O item inteiro cabe dentro da raiz (nada empurrado pra fora)."""
    p = it.mapToItem(raiz, QPointF(0, 0))
    return p.x() >= -folga and p.y() >= -folga and \
        p.x() + it.width() <= raiz.width() + folga and p.y() + it.height() <= raiz.height() + folga


def janela_pequena():
    longa = ("Revisar todas as anotações da semana e transformar os rascunhos em um resumo "
             "organizado pra estudar depois")
    skill_longa = db.add_skill("Desenvolvimento pessoal e profissional", "🧭", "#c27aa6")
    extras = [s["id"] for s in be.skills[:3]]
    db.add_task(longa, skill_longa, "epic", "daily", 45, "minutos de leitura concentrada", extras)
    be.refresh()
    win.setProperty("width", 900)
    win.setProperty("height", ALTURA_MIN)
    esperar(400)
    checar(win.property("minimumHeight") == ALTURA_MIN, "a altura mínima da janela não é 520")
    foto("19-missoes-900x520")

    # barra lateral: a versão e o placar do dia cabem na altura mínima
    versao = win.findChild(QObject, "versionLabel")
    placar = win.findChild(QObject, "todayCard")
    checar(versao is not None and dentro(versao, win.contentItem()),
           "a versão na barra lateral some com a janela na altura mínima")
    checar(placar is not None and dentro(placar, win.contentItem()),
           "o placar do dia (XP hoje) sai da barra lateral na altura mínima")
    if versao and placar:
        fim_versao = versao.mapToItem(win.contentItem(), QPointF(0, versao.height())).y()
        checar(fim_versao <= placar.mapToItem(win.contentItem(), QPointF(0, 0)).y(),
               "a versão fica por cima do placar do dia na altura mínima")

    # missão de título longo: título e detalhes encolhem, dificuldade e XP continuam no card
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar()
    win.findChild(QObject, "questsPage").setProperty("skillFilter", skill_longa)
    esperar(400)
    linha = next((it for it in itens() if it.metaObject().className().startswith("TaskRow")
                  and visivel(it) and it.property("task")["title"] == longa), None)
    checar(linha is not None, "missão de título longo não apareceu na lista")
    if linha:
        xp = next((it for it in itens(linha) if it.property("text") == "+100 XP"), None)
        checar(xp is not None and dentro(xp, linha), "título longo empurrou o XP pra fora do card")
        dif = next((it for it in itens(linha) if it.property("text") == "Épico"), None)
        checar(dif is not None and dentro(dif, linha), "título longo empurrou a dificuldade pra fora do card")
    win.findChild(QObject, "questsPage").setProperty("skillFilter", 0)
    foto("20-titulo-longo-900")

    # chefe com dois selos (Lendário + Capitão do Lorde) em 900px: dano e tempo continuam dentro do card
    atual = db.current_boss_row()
    antes = (atual["key"], atual["name"], atual["icon"], atual["category"])
    db.conn.execute("UPDATE bosses SET key='demonio', name='Arquidemônio', icon='😈', category='epic' "
                    "WHERE id=?", (atual["id"],))
    db.conn.commit()
    be.refresh()
    esperar(400)
    chefe = next((it for it in itens() if it.objectName() == "bossCard" and visivel(it)), None)
    checar(chefe is not None, "o card do chefe não apareceu em 900px")
    if chefe:
        for nome, oque in (("bossDamageLabel", "o rótulo DANO CAUSADO"), ("bossTimeLeft", "o tempo de combate")):
            alvo = next((it for it in itens(chefe) if it.objectName() == nome), None)
            checar(alvo is not None and dentro(alvo, chefe), f"{oque} sai do card do chefe em 900px")
    foto("21-chefe-capitao-900")
    capanga = next((it for it in itens() if it.objectName() == "minionCard" and visivel(it)), None)
    if capanga:
        for nome, oque in (("minionReward", "a recompensa"), ("minionHeal", "a cura")):
            alvo = next((it for it in itens(capanga) if it.objectName() == nome), None)
            checar(alvo is not None and dentro(alvo, capanga), f"{oque} sai do card do capanga em 900px")
    db.conn.execute("UPDATE bosses SET key=?, name=?, icon=?, category=? WHERE id=?", antes + (atual["id"],))
    db.conn.commit()
    be.refresh()
    esperar()

    # formulário de missão na altura mínima: rola, mostra a barra e o Salvar fica alcançável
    td = dialogo("taskDialog")
    td.openEdit(missao(longa))
    esperar(400)
    rolagem = next((it for it in itens(td.property("contentItem"))
                    if it.metaObject().className().startswith("QQuickFlickable")), None)
    checar(rolagem is not None and rolagem.property("interactive"),
           "formulário em janela baixa não ficou rolável")
    esmaecido = next((it for it in itens(td.property("contentItem"))
                      if it.objectName() == "dialogMoreFade"), None)
    checar(esmaecido is not None and esmaecido.isVisible(),
           "formulário cortado sem aviso de que tem mais conteúdo embaixo")
    salvar = achar("GameButton", text="Salvar")
    checar(salvar is not None, "botão Salvar não existe no formulário")
    if salvar and rolagem:
        mostrar(salvar)
        checar(dentro(salvar, rolagem), "não dá pra rolar até o Salvar em janela baixa")
        checar(esmaecido is None or not esmaecido.isVisible(),
               "esmaecido continua aparecendo no fim da rolagem")
    foto("21-formulario-520")
    td.close()
    esperar()

    # Evolução: em 900px o radar fica em cima e os números embaixo; em 1180px, lado a lado
    tecla(Qt.Key_4, Qt.ControlModifier)
    esperar(400)
    topo = win.findChild(QObject, "statsTopRow")
    checar(topo is not None and topo.property("wide") is False,
           "Evolução não empilhou o radar e os números em 900px")
    foto("22-evolucao-900")
    win.setProperty("width", 1180)
    win.setProperty("height", 760)
    esperar(400)
    checar(topo is not None and topo.property("wide") is True,
           "Evolução perdeu o lado a lado no tamanho padrão")
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar()


# ---------- review das skills (v1.20.0) ----------
def review_das_skills():
    from datetime import datetime, timedelta
    from levelup.db import fmt
    antigo = fmt(datetime.now() - timedelta(days=40))
    cardio = db.add_skill("Cardio", "🏃", "#5aa878")
    vazia = db.add_skill("Sem nada", "⭐", "#9a86c9")
    corrida = db.add_task("Correr 20 min", cardio, "medium", "daily")
    db.conn.execute("UPDATE skills SET created_at = ? WHERE id IN (?, ?)", (antigo, cardio, vazia))
    db.conn.execute("UPDATE tasks SET created_at = ? WHERE id = ?", (antigo, corrida))
    db.conn.execute("UPDATE task_schedule SET valid_from = ? WHERE task_id = ?", (antigo[:10], corrida))
    db.conn.commit()
    for k in (20, 15, 9):
        db.complete_task(corrida, ref=datetime.now() - timedelta(days=k))
    be.refresh()
    tecla(Qt.Key_3, Qt.ControlModifier)
    esperar(400)

    def card_de(nome):
        return next((it for it in itens() if it.metaObject().className().startswith("SkillCard")
                     and visivel(it) and it.property("skill")["name"] == nome), None)

    def filho(card, nome):
        return next((it for it in itens(card) if it.objectName() == nome), None)

    card = card_de("Cardio")
    checar(card is not None, "o card da skill parada não apareceu")
    if not card:
        return
    selo = filho(card, "rustTag")
    checar(selo is not None and visivel(selo), "skill parada há 9 dias sem o selo Enferrujando")
    ultimo = filho(card, "reviewLast")
    checar(ultimo is not None and ultimo.property("text") == "⏱ último XP há 9 dias",
           f"último XP errado no card: {ultimo and ultimo.property('text')}")
    sem = card_de("Sem nada")
    checar(sem is not None and not visivel(filho(sem, "rustTag")), "skill sem missões ganhou selo")
    checar(sem is not None and filho(sem, "reviewTrend").property("text") == "sem missões ligadas",
           "skill sem missões não mostra \"sem missões ligadas\"")

    # tooltip do morador ao passar o mouse no selo
    mostrar(card)
    passar_mouse(selo, y=12)
    esperar(500)
    dica = selo.findChild(QObject, "rustTip")
    checar(dica is not None and dica.property("opened"), "tooltip do selo não abriu")
    foto("40-selo-tooltip")

    # clicar no selo leva pras missões filtradas pela skill
    clicar(selo)
    esperar(400)
    qp = win.findChild(QObject, "questsPage")
    checar(win.property("currentPage") == 0, "o selo não levou pra tela de Missões")
    checar(qp.property("skillFilter") == cardio, "Missões não ficou filtrada pela skill do selo")
    checar(achar("TaskRow") is not None and achar("TaskRow").property("task")["title"] == "Correr 20 min",
           "a missão da skill não apareceu no filtro")
    foto("41-missoes-filtradas")
    qp.setProperty("skillFilter", 0)

    # janela pequena: selo e review continuam dentro do card
    win.setProperty("width", 900)
    win.setProperty("height", 520)
    tecla(Qt.Key_3, Qt.ControlModifier)
    esperar(400)
    card = card_de("Cardio")
    mostrar(card)
    for nome, oque in (("reviewLast", "o último XP"), ("reviewTrend", "a tendência")):
        alvo = filho(card, nome)
        checar(alvo is not None and dentro(alvo, card), f"{oque} sai do card da skill em 900px")
    selo = filho(card, "rustTag")
    p = selo.mapToItem(card, QPointF(0, 0))
    checar(p.x() >= 0 and p.x() + selo.width() <= card.width(), "o selo sai do card em 900px")
    foto("42-skills-900")
    win.setProperty("width", 1180)
    win.setProperty("height", 760)
    db.archive_skill(cardio)
    db.archive_skill(vazia)
    be.refresh()
    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar()


# ---------- resetar o progresso (v1.19.0) ----------
def relatorio():
    """Card do relatório pro Claude nas Configurações (v1.21.0)."""
    arquivo = Path(tmp.name) / "relatorio-claude.md"
    checar(arquivo.exists(), "o relatório não foi gerado ao abrir o app")
    arquivo.unlink(missing_ok=True)
    nome = next(it for it in itens() if it.metaObject().className() == "QQuickText"
                and it.property("text") == "Configurações" and visivel(it))
    clicar(nome.parentItem())
    esperar()
    sd = dialogo("settingsDialog")
    card = achar("QQuickRectangle", objectName="reportCard")
    checar(card is not None, "card do relatório não aparece nas Configurações")
    caminho = achar("QQuickTextEdit", objectName="reportPathText")
    checar(caminho is not None and str(caminho.property("text")).endswith("relatorio-claude.md"),
           "o card não mostra o caminho do relatório")
    sd.scrollTo(card)
    esperar()
    foto("33-relatorio-pro-claude")
    clicar(achar("GameButton", objectName="reportUpdateButton"))
    esperar()
    checar(arquivo.exists(), "Atualizar agora não gravou o relatório")
    status = achar("QQuickText", objectName="reportStatus")
    checar(status is not None and str(status.property("text")).startswith("Atualizado hoje às"),
           f"status do relatório errado: {status.property('text') if status else None}")
    texto = arquivo.read_text(encoding="utf-8")
    checar(texto.startswith("# Level UP: relatório pro Claude") and "## Missões ativas" in texto,
           "relatório gravado sem as seções")
    sd.close()
    esperar()


def resetar():
    db.set_setting("telegram_token", "123:abc")
    db.set_setting("player_name", "Miguel Teste")
    nome = next(it for it in itens() if it.metaObject().className() == "QQuickText"
                and it.property("text") == "Configurações" and visivel(it))
    clicar(nome.parentItem())
    esperar()
    sd = dialogo("settingsDialog")
    checar(sd.property("opened"), "Configurações não abriu")
    abrir = achar("GameButton", objectName="resetOpenButton")
    checar(abrir is not None, "botão Resetar progresso não aparece nas Configurações")
    sd.scrollTo(abrir)
    esperar()
    foto("30-zona-de-perigo")
    clicar(abrir)
    esperar()
    rd = dialogo("resetDialog")
    checar(rd.property("opened") and not sd.property("opened"), "Resetar não trocou pro diálogo de confirmação")
    btn = achar("GameButton", objectName="resetConfirmButton")
    checar(not btn.isEnabled(), "Resetar tudo habilitado sem digitar a palavra")
    digitar("resetar errado")
    checar(not btn.isEnabled(), "Resetar tudo habilitado com texto errado")
    tecla(Qt.Key_A, Qt.ControlModifier)
    digitar("resetar")
    checar(btn.isEnabled(), "Resetar tudo não habilitou com a palavra (minúscula vale)")
    antes = db.conn.execute("SELECT COUNT(*) FROM xp_events").fetchone()[0]
    rd.scrollTo(btn)
    esperar()
    foto("31-confirmar-reset")
    clicar(btn)
    esperar(400)
    checar(rd.property("done") is True, "diálogo não mostrou o fim do reset")
    caminho = str(rd.property("backupPath"))
    checar(caminho.endswith(".db") and Path(os.path.expanduser(caminho)).exists(), f"backup não foi criado: {caminho}")
    checar(antes > 0 and db.conn.execute("SELECT COUNT(*) FROM xp_events").fetchone()[0] == 0,
           "o reset não zerou o histórico")
    checar(be.profile.get("level") == 1, "nível não voltou pro 1")
    checar(db.get_setting("telegram_token") == "123:abc", "o reset desconectou o Telegram")
    checar(be.profile.get("name") == "Miguel Teste", "o reset trocou o nome do jogador")
    checar(be.village.get("chaptersDone") == 0, "a vila não voltou pro começo")
    foto("32-reset-feito")
    clicar(achar("GameButton", objectName="resetDoneButton"))
    esperar()
    checar(not rd.property("opened"), "Fechar não fechou o diálogo do reset")


# ---------- roteiro ----------
def roteiro():
    esperar(500)

    # atalhos de página
    for i, key in enumerate([Qt.Key_2, Qt.Key_3, Qt.Key_4, Qt.Key_5, Qt.Key_1]):
        tecla(key, Qt.ControlModifier)
        checar(win.property("currentPage") == [1, 2, 3, 4, 0][i], f"Ctrl+{[2, 3, 4, 5, 1][i]} não trocou a página")

    # nova missão pelo atalho
    tecla(Qt.Key_N, Qt.ControlModifier)
    esperar()
    td = dialogo("taskDialog")
    checar(td.property("opened"), "Ctrl+N não abriu a nova missão")
    salvar = achar("GameButton", text="Salvar")
    checar(salvar is not None and not salvar.isEnabled(), "Salvar habilitado com título vazio")
    tecla(Qt.Key_Return)                                     # Enter vazio não salva
    checar(td.property("opened"), "Enter com título vazio fechou o diálogo")
    digitar("   ")
    checar(not salvar.isEnabled(), "Salvar habilitado com título só de espaços")
    td.property("contentItem")  # noqa
    tecla(Qt.Key_A, Qt.ControlModifier)
    digitar("Ler livro de design")
    checar(salvar.isEnabled(), "Salvar não habilitou com título preenchido")
    clicar(achar("ChoiceChip", label="Com progresso"))
    checar(not salvar.isEnabled(), "Salvar habilitado com progresso e sem meta")
    digitar("0")
    checar(not salvar.isEnabled(), "Salvar habilitado com meta 0")
    tecla(Qt.Key_Backspace)
    digitar("30")
    checar(salvar.isEnabled(), "Salvar não habilitou com meta 30")
    clicar(achar("ChoiceChip", label="Difícil"))
    clicar(achar("ChoiceChip", label="Semanal"))
    extra = next((it for it in itens() if it.metaObject().className().startswith("ChoiceChip")
                  and visivel(it) and str(it.property("label")).startswith("+") and "Inglês" in str(it.property("label"))), None)
    clicar(extra)
    foto("01-nova-missao")
    clicar(salvar)
    esperar()
    t = missao("Ler livro de design")
    checar(t is not None, "missão nova não foi criada")
    if t:
        checar((t["difficulty"], t["recurrence"], t["target"]) == ("hard", "weekly", 30),
               f"missão criada com dados errados: {t['difficulty']}, {t['recurrence']}, {t['target']}")
        checar(t["extraSkills"] and "Inglês" in str(t["extraSkills"]), "skill extra não foi salva")
    checar(not td.property("opened"), "diálogo não fechou depois de salvar")

    # editar pela linha (lápis) e excluir com confirmação
    linha = next((it for it in itens() if it.metaObject().className().startswith("TaskRow")
                  and it.property("task") and it.property("task")["title"] == "Ler livro de design"), None)
    checar(linha is not None, "missão nova não aparece na lista")
    if linha:
        passar_mouse(linha)
        lapis = next((it for it in itens(linha) if it.metaObject().className() == "QQuickText"
                      and it.property("text") == "✏️"), None)
        clicar(lapis.parentItem())
        esperar()
        checar(td.property("opened") and td.property("taskId") == t["id"], "lápis não abriu a edição")
        tecla(Qt.Key_A, Qt.ControlModifier)
        digitar("Ler livro de UX")
        tecla(Qt.Key_Return)                                 # Enter salva
        esperar()
        checar(missao("Ler livro de UX") is not None, "Enter não salvou a edição do título")
        # excluir
        linha = next(it for it in itens() if it.metaObject().className().startswith("TaskRow")
                     and it.property("task")["title"] == "Ler livro de UX")
        passar_mouse(linha)
        lapis = next(it for it in itens(linha) if it.metaObject().className() == "QQuickText"
                     and it.property("text") == "✏️")
        clicar(lapis.parentItem())
        esperar()
        clicar(achar("GameButton", text="Excluir"))
        checar(missao("Ler livro de UX") is not None, "excluiu sem pedir confirmação")
        clicar(achar("GameButton", text="Confirmar exclusão"))
        esperar()
        checar(missao("Ler livro de UX") is None, "exclusão confirmada não apagou a missão")

    # Esc fecha diálogo sem salvar
    tecla(Qt.Key_N, Qt.ControlModifier)
    esperar()
    digitar("Não devia salvar")
    tecla(Qt.Key_Escape)
    esperar()
    checar(not td.property("opened"), "Esc não fechou a nova missão")
    checar(missao("Não devia salvar") is None, "Esc salvou a missão")

    # skills: nova pelo atalho, editar pelo raio-x, excluir
    tecla(Qt.Key_3, Qt.ControlModifier)
    tecla(Qt.Key_N, Qt.ControlModifier)
    esperar()
    sd = dialogo("skillDialog")
    checar(sd.property("opened"), "Ctrl+N na tela de Skills não abriu nova skill")
    salvar = achar("GameButton", text="Salvar")
    checar(not salvar.isEnabled(), "Salvar skill habilitado com nome vazio")
    digitar("Coquetelaria")
    clicar(salvar)
    esperar()
    sk = next((s for s in be.skills if s["name"] == "Coquetelaria"), None)
    checar(sk is not None, "skill nova não foi criada")
    if sk:
        card = next(it for it in itens() if it.metaObject().className().startswith("SkillCard")
                    and it.property("skill")["name"] == "Coquetelaria")
        clicar(card)
        esperar(600)          # deixa a animação de abrir terminar (no Windows do GitHub ela demora mais)
        xd = dialogo("xrayDialog")
        checar(xd.property("opened"), "clicar no card não abriu o raio-x")
        foto("02-raio-x-vazio")
        editar = achar("GameButton", text="✎  Editar")
        diag = []
        if editar is not None:
            pe = editar.mapToScene(QPointF(editar.width() / 2, editar.height() / 2))
            diag.append(f"janela {win.width()}x{win.height()}, raio-x {xd.property('width')}x{xd.property('height')} "
                        f"em ({xd.property('x')}, {xd.property('y')}), skill do raio-x "
                        f"{(xd.property('info') or {}).get('name') if hasattr(xd.property('info'), 'get') else xd.property('info')}, "
                        f"Editar {editar.width():.0f}x{editar.height():.0f} no ponto ({pe.x():.0f}, {pe.y():.0f})")
        else:
            diag.append("botão Editar não encontrado no raio-x")
        clicar(editar)
        esperar(600)
        foto("03-editar-skill")
        if not (sd.property("opened") and sd.property("skillId") == sk["id"]):
            diag.append(f"depois do clique: raio-x aberto={xd.property('opened')}, skill aberto={sd.property('opened')}, "
                        f"skillId={sd.property('skillId')} (esperado {sk['id']})")
            print("DIAGNÓSTICO: " + " | ".join(diag))
        checar(sd.property("opened") and sd.property("skillId") == sk["id"], "Editar do raio-x não abriu a skill")
        clicar(achar("GameButton", text="Excluir"))
        clicar(achar("GameButton", text="Confirmar exclusão"))
        esperar()
        checar(all(s["name"] != "Coquetelaria" for s in be.skills), "skill não foi excluída")

    tecla(Qt.Key_1, Qt.ControlModifier)
    esperar()
    dias_da_semana()
    bestiario()
    capangas()
    janela_pequena()
    review_das_skills()
    relatorio()
    resetar()
    if avisos:
        problemas.append("avisos do QML: " + " | ".join(avisos[:5]))
    print("ROTEIRO OK" if not problemas else "PROBLEMAS:\n- " + "\n- ".join(problemas))
    app.quit()


def rodar():
    try:
        roteiro()
    except Exception:
        import traceback
        traceback.print_exc()
        print("PROBLEMAS:\n- o roteiro parou no meio (erro acima)")
        if problemas:
            print("- " + "\n- ".join(problemas))
        app.exit(1)


QTimer.singleShot(0, rodar)
codigo = app.exec()
del eng
sys.exit(codigo)
