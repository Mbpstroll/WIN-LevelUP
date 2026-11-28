"""As 50 conquistas do Level Up (doc "Level Up: conquistas").

Cada conquista lê uma métrica calculada a partir do histórico (ver
db.Database.achievement_metrics). As de níveis têm 7 limites, do Ferro ao
Diamante; as únicas têm `tiers = None` e desbloqueiam quando a métrica é 1.
"""

TIER_NAMES = ["Ferro", "Bronze", "Prata", "Ouro", "Platina", "Esmeralda", "Diamante"]
TIER_COLORS = ["#9ca3af", "#cd7f32", "#d1d5db", "#fbbf24", "#a5f3fc", "#34d399", "#93c5fd"]
TITLE_TIER = 4  # o título é liberado no Ouro

CATEGORIES = [
    ("jornada", "Jornada", "🧭"),
    ("constancia", "Constância", "🔥"),
    ("skills", "Skills", "🛡️"),
    ("chefes", "Caçador de chefes", "⚔️"),
    ("pedravale", "Pedravale", "🏘️"),
    ("secretas", "Secretas", "🔒"),
]

# número, chave, categoria, nome, como conquistar, métrica, limites (ou None), título, ícone
ACHIEVEMENTS = [
    # Jornada
    (1, "aventureiro", "jornada", "Aventureiro", "Missões concluídas", "missions",
     [1, 10, 50, 150, 400, 1000, 2500], "Incansável", "📜"),
    (2, "ascensao", "jornada", "Ascensão", "Nível geral", "general_level",
     [2, 4, 6, 8, 10, 15, 20], "O Ascendido", "👑"),
    (3, "acumulador", "jornada", "Acumulador de XP", "XP total", "total_xp",
     [500, 2000, 5000, 15000, 40000, 100000, 250000], "Sábio da Experiência", "✨"),
    (4, "epicos", "jornada", "Feitos épicos", "Missões épicas concluídas", "epic_missions",
     [1, 5, 15, 40, 80, 150, 300], "Lenda Viva", "🌟"),
    (5, "dificil", "jornada", "Sem medo do difícil", "Missões difíceis concluídas", "hard_missions",
     [5, 25, 75, 200, 500, 1000, 2000], "Destemido", "💢"),
    (6, "passo", "jornada", "Passo a passo", "Missões com progresso concluídas", "progress_missions",
     [1, 10, 30, 75, 150, 300, 600], "Paciente", "🪜"),
    (7, "produtivo", "jornada", "Dia produtivo", "XP ganho em um único dia", "best_day_xp",
     [100, 200, 300, 400, 500, 650, 800], "Máquina de Produtividade", "⚡"),
    (8, "rotina", "jornada", "Rotina semanal", "Missões semanais concluídas", "weekly_missions",
     [1, 5, 15, 30, 60, 100, 200], "Metódico", "🗓️"),
    (9, "marcos", "jornada", "Marcos da vida", "Missões únicas concluídas", "once_missions",
     [1, 5, 15, 30, 50, 80, 120], "Realizador", "🏁"),

    # Constância
    (10, "chama", "constancia", "Chama acesa", "Dias seguidos com XP", "best_streak",
     [3, 7, 14, 30, 60, 120, 365], "Chama Eterna", "🔥"),
    (11, "presenca", "constancia", "Presença", "Dias ativos no total", "active_days",
     [7, 30, 60, 100, 200, 365, 730], "Sempre Presente", "📅"),
    (12, "semana_perfeita", "constancia", "Semana perfeita", "Semanas com XP nos 7 dias", "perfect_weeks",
     [1, 3, 8, 15, 26, 40, 52], "Impecável", "💯"),
    (13, "mes_impecavel", "constancia", "Mês impecável", "Meses com XP em todos os dias", "perfect_months",
     [1, 2, 3, 5, 8, 10, 12], "Disciplinado", "🗓"),
    (14, "dever", "constancia", "Dever cumprido", "Dias com todas as diárias feitas", "all_dailies_days",
     [1, 10, 30, 75, 150, 300, 500], "Cumpridor", "✅"),
    (15, "habito", "constancia", "Hábito de ferro", "Dias seguidos fazendo a mesma diária", "best_task_streak",
     [7, 14, 30, 60, 100, 180, 365], "Vontade de Ferro", "⛓️"),
    (16, "madrugador", "constancia", "Madrugador", "Missões concluídas antes das 8h", "early_missions",
     [5, 20, 50, 100, 200, 350, 500], "Madrugador", "🌅"),
    (17, "sem_pausa", "constancia", "Sem pausa", "Semanas seguidas com XP", "best_week_streak",
     [2, 4, 8, 12, 26, 39, 52], "Implacável", "🏃"),

    # Skills
    (18, "especialista", "skills", "Especialista", "Nível da sua skill mais alta", "max_skill_level",
     [2, 3, 5, 8, 10, 12, 15], "Mestre", "🎯"),
    (19, "versatil", "skills", "Versátil", "Skills no nível 5 ou mais", "skills_lv5",
     [1, 2, 3, 4, 5, 6, 8], "Versátil", "🎭"),
    (20, "equilibrio", "skills", "Equilíbrio", "Todas as skills pelo menos nesse nível", "min_skill_level",
     [2, 3, 4, 5, 6, 8, 10], "Equilibrado", "⚖️"),
    (21, "dois_coelhos", "skills", "Dois coelhos", "Missões com skills extras concluídas", "multi_missions",
     [1, 10, 30, 75, 150, 300, 500], "Estrategista", "🐇"),
    (22, "evolucao", "skills", "Evolução constante", "Level ups de skill no total", "skill_levelups",
     [3, 5, 10, 15, 20, 30, 40], "Em Evolução", "📈"),
    (23, "foco", "skills", "Semana de foco", "XP numa única skill em uma semana", "best_skill_week",
     [100, 200, 350, 500, 750, 1000, 1500], "Focado", "🔍"),
    (24, "polivalente", "skills", "Polivalente", "Semanas com XP em todas as skills", "all_skills_weeks",
     [1, 4, 10, 20, 30, 40, 52], "Polímata", "🌈"),
    (25, "talento", "skills", "Novo talento", "Criar uma skill nova", "created_skill",
     None, "Curioso", "🌱"),

    # Caçador de chefes
    (26, "cacador", "chefes", "Caçador", "Chefes derrotados", "bosses_defeated",
     [1, 5, 10, 20, 35, 50, 100], "Caçador de Monstros", "🗡️"),
    (27, "quebra_horda", "chefes", "Quebra-horda", "Capitães do Lorde derrotados", "captains_defeated",
     [1, 3, 5, 8, 12, 16, 20], "Flagelo da Horda", "🪓"),
    (28, "mata_lendas", "chefes", "Mata-lendas", "Chefes Lendários derrotados", "legendaries_defeated",
     [1, 2, 3, 5, 8, 12, 20], "Matador de Lendas", "🐉"),
    (29, "bestiario", "chefes", "Bestiário", "Chefes diferentes derrotados (são 23)", "distinct_bosses",
     [3, 6, 10, 14, 18, 21, 23], "Estudioso de Bestas", "📖"),
    (30, "invicto", "chefes", "Invicto", "Semanas seguidas derrotando o chefe", "best_boss_streak",
     [2, 3, 4, 6, 8, 12, 20], "Invicto", "🛡️"),
    (31, "persistencia", "chefes", "Persistência", "Chefes derrotados depois de sobreviverem uma semana",
     "persistent_wins", [1, 3, 5, 10, 15, 20, 30], "Persistente", "🧗"),
    (32, "relampago", "chefes", "Vitória relâmpago", "Derrotar um chefe até quarta-feira", "quick_win",
     None, "Relâmpago", "⚡"),
    (33, "conheca", "chefes", "Conheça seu inimigo",
     "Derrotar um chefe de cada categoria (Humanoide, Monstro, Aberração e Lendário)", "all_categories",
     None, "Caçador Experiente", "🧠"),
    (34, "tirania", "chefes", "Fim da tirania", "Derrotar o Lorde Cinzento", "lord_defeated",
     None, "Ruína do Lorde Cinzento", "🦹"),

    # Pedravale
    (35, "amigo_moradores", "pedravale", "Amigo dos moradores", "Pedidos dos moradores atendidos",
     "sides_done", [1, 10, 25, 50, 100, 200, 400], "Amigo do Povo", "🤝"),
    (36, "tesouro", "pedravale", "Tesouro", "Ouro ganho no total", "gold_earned",
     [500, 2000, 5000, 15000, 40000, 100000, 250000], "Mão de Ouro", "💰"),
    (37, "amigo_todos", "pedravale", "Amigo de todos", "Pedidos atendidos em cada uma das 6 categorias",
     "min_side_category", [1, 3, 5, 10, 20, 35, 50], "Querido da Vila", "🫶"),
    (38, "cofre", "pedravale", "Cofre cheio", "Ouro guardado no cofre ao mesmo tempo", "max_balance",
     [100, 300, 600, 1000, 2000, 4000, 8000], "Tesoureiro", "🪙"),
    (39, "ato1", "pedravale", "Das cinzas", "Concluir o Ato I", "act1", None, "Reconstrutor", "🌉"),
    (40, "ato2", "pedravale", "Muralhas erguidas", "Concluir o Ato II", "act2", None, "Guardião das Muralhas", "🧱"),
    (41, "ato3", "pedravale", "Aliança forjada", "Concluir o Ato III", "act3", None, "Diplomata", "🤝"),
    (42, "heroi", "pedravale", "Herói de Pedravale", "Concluir a campanha (Festival da Liberdade)",
     "campaign_done", None, "Herói de Pedravale", "🎆"),
    (43, "prospera", "pedravale", "Pedravale próspera", "Concluir os 5 projetos de crescimento",
     "post_done", None, "Senhor de Pedravale", "🏰"),

    # Secretas
    (44, "coruja", "secretas", "Coruja noturna", "Concluir uma missão entre meia-noite e 4h",
     "night_owl", None, "Coruja Noturna", "🦉"),
    (45, "retorno", "secretas", "O retorno do herói", "Voltar a ganhar XP depois de 7 dias ou mais parado",
     "comeback", None, "O Retornado", "🔄"),
    (46, "ultimo_minuto", "secretas", "No último minuto", "Derrotar um chefe no domingo depois das 22h",
     "last_minute", None, "Sangue Frio", "⏰"),
    (47, "golpe_final", "secretas", "Golpe final épico",
     "Dar o golpe que derrota um chefe com uma missão Épica", "epic_finisher", None, "Executor", "💥"),
    (48, "dia_lendario", "secretas", "Dia lendário", "Ganhar 1.000 XP em um único dia",
     "legendary_day", None, "Lendário", "🌠"),
    (49, "colecionador", "secretas", "Colecionador", "Desbloquear 25 conquistas", "collector",
     None, "Colecionador", "🏆"),
    (50, "diamante", "secretas", "Brilho de diamante", "Levar qualquer conquista até o nível Diamante",
     "any_diamond", None, "Lapidado", "💎"),
]

BY_KEY = {a[1]: a for a in ACHIEVEMENTS}


def tier_for(value, tiers):
    """Quantos níveis a métrica já alcançou (0 = nada, 7 = Diamante; únicas: 0 ou 1)."""
    if tiers is None:
        return 1 if value else 0
    return sum(1 for t in tiers if value >= t)


def title_unlocked(tier, tiers):
    return tier >= (TITLE_TIER if tiers else 1)
