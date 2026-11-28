"""Regras de XP e curva de níveis."""

# chave -> (rótulo, XP)
DIFFICULTIES = {
    "easy": ("Fácil", 10),
    "medium": ("Médio", 25),
    "hard": ("Difícil", 50),
    "epic": ("Épico", 100),
}

RECURRENCES = {
    "daily": "Diária",
    "weekly": "Semanal",
    "once": "Única",
}

# Base da curva. O nível geral recebe XP de todas as skills,
# então precisa de uma base maior pra não subir rápido demais.
SKILL_BASE = 100
GENERAL_BASE = 200
EXPONENT = 1.5


def xp_for_difficulty(key: str) -> int:
    return DIFFICULTIES.get(key, DIFFICULTIES["medium"])[1]


def secondary_xp(full: int) -> int:
    """Skills extras de uma missão ganham metade do XP (arredondado pra cima)."""
    return (full + 1) // 2


def gold_for(full: int) -> int:
    """Ouro de uma missão: metade do XP (Fácil 5, Médio 12, Difícil 25, Épico 50)."""
    return full // 2


def proportional(full: int, old: int, new: int, target: int) -> int:
    """XP de um registro parcial de progresso.

    Calculado pela diferença acumulada, então a soma de todos os registros
    sempre fecha exatamente no XP cheio da missão.
    """
    if target <= 0:
        return full
    old = max(0, min(old, target))
    new = max(0, min(new, target))
    return full * new // target - full * old // target


# ---------- escuta (recados do Bardo UP) ----------
LISTENING_LEVELS = {"A1": 0.7, "A2": 0.85, "B1": 1.0, "B2": 1.2, "C1": 1.4, "C2": 1.5}
LISTENING_FULL_MINUTES = 30   # depois disso, cada minuto vale metade
LISTENING_HIDDEN_BONUS = 1.5  # modo "---" (texto escondido)
LISTENING_REPEAT = 0.1        # da segunda vez em diante


def listening_xp(minutes: float, level: str, mode: str, times_finished: int,
                 medium_mission_xp: int) -> int:
    """XP de um texto ouvido no Bardo UP.

    15 minutos de um texto B1 visível valem uma missão Média. Os primeiros 30 minutos
    contam inteiros e o resto pela metade; o nível multiplica; o modo "---" dá +50%;
    repetir o texto vale 10%. Arredonda pro inteiro mais próximo, mínimo 1.
    """
    minutes = max(0.0, float(minutes))
    full = LISTENING_FULL_MINUTES
    effective = min(minutes, full) + max(0.0, minutes - full) / 2
    value = effective * medium_mission_xp / 15
    value *= LISTENING_LEVELS.get(str(level).upper(), 1.0)
    if mode == "escondido":
        value *= LISTENING_HIDDEN_BONUS
    if int(times_finished) >= 2:
        value *= LISTENING_REPEAT
    return max(1, int(value + 0.5 + 1e-9))


def xp_to_next(level: int, base: int) -> int:
    """XP necessário pra ir do `level` pro `level + 1`."""
    return int(round(base * level ** EXPONENT))


def level_info(total_xp: int, base: int) -> dict:
    """Converte XP total em nível + progresso dentro do nível."""
    level = 1
    remaining = max(0, int(total_xp))
    needed = xp_to_next(level, base)
    while remaining >= needed:
        remaining -= needed
        level += 1
        needed = xp_to_next(level, base)
    return {
        "level": level,
        "xpInto": remaining,
        "xpNeeded": needed,
        "progress": remaining / needed if needed else 0.0,
        "totalXp": int(total_xp),
    }


def title_for_level(level: int) -> str:
    titles = [
        (1, "Aprendiz"),
        (5, "Aventureiro"),
        (10, "Veterano"),
        (20, "Herói"),
        (35, "Campeão"),
        (50, "Lenda"),
    ]
    current = titles[0][1]
    for min_level, name in titles:
        if level >= min_level:
            current = name
    return current
