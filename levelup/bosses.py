"""Bestiário do chefe semanal."""

import math
import random

# chave da categoria -> (rótulo, chance, multiplicador de vida)
CATEGORIES = {
    "easy": ("Humanoide", 50, 0.60),
    "medium": ("Monstro", 30, 0.85),
    "hard": ("Aberração", 15, 1.05),
    "epic": ("Lendário", 5, 1.30),
}

# chave, nome, ícone
BESTIARY = {
    "easy": [
        ("goblin", "Goblin Saqueador", "👺"),
        ("kobold", "Kobold Trapaceiro", "🦎"),
        ("orc", "Chefe Orc", "👹"),
        ("bandido", "Bandido da Estrada", "🗡️"),
        ("pirata", "Capitão Pirata", "🏴‍☠️"),
        ("soldado", "Soldado Desertor", "⚔️"),
    ],
    "medium": [
        ("lobo", "Lobo Alfa", "🐺"),
        ("aranha", "Aranha Gigante", "🕷️"),
        ("ogro", "Ogro do Pântano", "🧌"),
        ("grifo", "Grifo Real", "🦅"),
        ("hidra", "Hidra de Três Cabeças", "🐍"),
        ("cubo", "Cubo Gelatinoso", "🟩"),
    ],
    "hard": [
        ("zumbi", "Zumbi Putrefato", "🧟"),
        ("esqueleto", "Esqueleto Guerreiro", "💀"),
        ("mumia", "Múmia Ancestral", "⚱️"),
        ("golem", "Golem de Pedra", "🗿"),
        ("observador", "Observador", "👁️"),
        ("devorador", "Devorador de Mentes", "🦑"),
    ],
    "epic": [
        ("dragao", "Dragão Ancião", "🐉"),
        ("ciclope", "Ciclope", "🌋"),
        ("rakshasa", "Rakshasa", "🐯"),
        ("demonio", "Arquidemônio", "😈"),
        ("entidade", "Entidade do Vazio", "🌌"),
    ],
}

# XP semanal assumido enquanto ainda não existe histórico
DEFAULT_WEEKLY_XP = 300
MIN_HP = 100


def roll(rng: random.Random | None = None, avoid_key: str | None = None) -> dict:
    """Sorteia categoria pelas chances e um chefe dentro dela."""
    rng = rng or random
    keys = list(CATEGORIES)
    category = rng.choices(keys, weights=[CATEGORIES[k][1] for k in keys])[0]
    options = [b for b in BESTIARY[category] if b[0] != avoid_key] or BESTIARY[category]
    key, name, icon = rng.choice(options)
    return {"key": key, "name": name, "icon": icon, "category": category}


def hp_for(category: str, weekly_xp_avg: float) -> int:
    """Vida adaptativa: proporcional ao seu ritmo recente de XP por semana."""
    base = weekly_xp_avg if weekly_xp_avg > 0 else DEFAULT_WEEKLY_XP
    hp = base * CATEGORIES[category][2]
    return max(MIN_HP, int(math.ceil(hp / 10.0)) * 10)


# ---------- capangas (inimigos diários, v1.15.0) ----------
# Cada chefe tem dois capangas, que se revezam de segunda a sexta
# (seg/qua/sex o primeiro, ter/qui o segundo). Sábado e domingo não têm capanga.
# chave do chefe -> [(chave, nome, ícone), (chave, nome, ícone)]
MINIONS = {
    "goblin": [("goblin_batedor", "Goblin Batedor", "🥾"),
               ("goblin_ladrao", "Ladrãozinho Goblin", "💰")],
    "kobold": [("kobold_minerador", "Kobold Minerador", "⛏️"),
               ("kobold_armadilheiro", "Kobold Armadilheiro", "⛓️")],
    "orc": [("orc_brutamontes", "Orc Brutamontes", "🪓"),
            ("orc_tambor", "Tambor de Guerra Orc", "🥁")],
    "bandido": [("bandido_vigia", "Vigia da Estrada", "🔭"),
                ("bandido_punguista", "Punguista", "👛")],
    "pirata": [("pirata_marujo", "Marujo Pirata", "⚓"),
               ("pirata_papagaio", "Papagaio Pirata", "🦜")],
    "soldado": [("soldado_recruta", "Recruta Desertor", "🛡️"),
                ("soldado_besteiro", "Besteiro Desertor", "🎯")],
    "lobo": [("lobo_uivador", "Lobo Uivador", "🌕"),
             ("lobo_batedor", "Lobo Batedor", "🐾")],
    "aranha": [("aranha_filhote", "Aranha Filhote", "🕸️"),
               ("aranha_tecela", "Aranha Tecelã", "🧵")],
    "ogro": [("ogro_sapo", "Sapo do Pântano", "🐸"),
             ("ogro_lacaio", "Lacaio do Ogro", "🪵")],
    "grifo": [("grifo_filhote", "Filhote de Grifo", "🪶"),
              ("grifo_corvo", "Corvo Vigia", "🐦")],
    "hidra": [("hidra_cria", "Cria da Hidra", "🥚"),
              ("hidra_enguia", "Enguia do Lago", "⚡")],
    "cubo": [("cubo_lodo", "Lodo Verde", "🟢"),
             ("cubo_gosma", "Gosma Ácida", "🧪")],
    "zumbi": [("zumbi_rastejante", "Zumbi Rastejante", "🖐️"),
              ("zumbi_carnical", "Carniçal", "🍖")],
    "esqueleto": [("esqueleto_arqueiro", "Esqueleto Arqueiro", "🏹"),
                  ("esqueleto_cao", "Cão de Ossos", "🦴")],
    "mumia": [("mumia_escaravelho", "Escaravelho Sagrado", "🐞"),
              ("mumia_servo", "Servo Embalsamado", "🧻")],
    "golem": [("golem_cascalho", "Golem de Cascalho", "🪨"),
              ("golem_gargula", "Gárgula", "🦇")],
    "observador": [("observador_olho", "Olho Flutuante", "🔮"),
                   ("observador_espiao", "Espião Hipnotizado", "🕶️")],
    "devorador": [("devorador_servo", "Servo sem Mente", "🌀"),
                  ("devorador_cerebro", "Cérebro Rastejante", "🧠")],
    "dragao": [("dragao_dragonete", "Dragonete", "🦎"),
               ("dragao_cultista", "Cultista do Dragão", "🕯️")],
    "ciclope": [("ciclope_ferreiro", "Ferreiro do Ciclope", "🔨"),
                ("ciclope_pastor", "Pastor de Cabras", "🐐")],
    "rakshasa": [("rakshasa_ilusao", "Ilusão Rakshasa", "🎭"),
                 ("rakshasa_tigre", "Tigre Servo", "🐅")],
    "demonio": [("demonio_diabrete", "Diabrete", "👿"),
                ("demonio_cao", "Cão Infernal", "🔥")],
    "entidade": [("entidade_sombra", "Sombra do Vazio", "🌑"),
                 ("entidade_eco", "Eco Estelar", "✨")],
    # na semana do Lorde Cinzento, quem aparece são os soldados dele
    "lorde": [("lorde_soldado", "Soldado Cinzento", "🪖"),
              ("lorde_batedor", "Batedor Cinzento", "🐎")],
}

MINION_HP_SHARE = 0.60      # vida = 60% do XP de um dia útil típico
MINION_MIN_HP = 30
MINION_GOLD = 3             # recompensa fixa, vai direto pro cofre
DEFAULT_DAILY_XP = DEFAULT_WEEKLY_XP / 5   # sem histórico ainda


def minion_for(boss_key: str, weekday: int) -> tuple:
    """Qual dos dois capangas do chefe aparece nesse dia (0 = segunda)."""
    options = MINIONS.get(boss_key) or MINIONS["goblin"]
    return options[weekday % len(options)]


def minion_hp(weekday_xp_avg: float) -> int:
    """60% do XP médio de um dia útil com atividade, arredondado pra cima de 5 em 5."""
    base = weekday_xp_avg if weekday_xp_avg > 0 else DEFAULT_DAILY_XP
    return max(MINION_MIN_HP, int(math.ceil(base * MINION_HP_SHARE / 5.0)) * 5)
