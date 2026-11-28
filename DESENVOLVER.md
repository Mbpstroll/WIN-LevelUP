# Guia pra mexer no Level UP para Windows

Este guia é pra quem quer mudar alguma coisa no app, sozinho ou com a ajuda de uma IA. Se você vai usar o Claude, pode entregar este arquivo pra ele: está tudo escrito pra que ele entenda o projeto antes de mexer.

## Como pedir ajuda pro Claude

**Com o Claude Code** (o Claude que roda no seu computador e executa comandos): abra a pasta do projeto nele. Ele lê o `CLAUDE.md` sozinho, que manda ler este guia. Depois é só pedir o que você quer.

**No chat do claude.ai:** anexe este arquivo e os arquivos do código que tiverem a ver com o pedido, e cole algo assim:

> Leia o DESENVOLVER.md anexado antes de qualquer coisa. Quero mudar [o que você quer] no Level UP para Windows. Me mostre o plano e as decisões em aberto antes de escrever código, siga as regras do guia e me diga exatamente quais arquivos trocar.

No chat, o Claude não consegue rodar nada no seu computador. Então você testa cada mudança e conta pra ele o que aconteceu (um print ajuda muito).

## O que é o projeto

Um app desktop de produtividade gamificada, em **Python + PySide6 (Qt 6) + QML**, com os dados num **SQLite** local. Nasceu como um app pessoal pro Linux Mint e foi convertido pro Windows a partir da v1.21.1 do original. O código ainda roda no Linux (é assim que os testes rodam fora do Windows), mas o alvo é o Windows.

```
main.py                 abre o app, carrega o QML, garante uma cópia só aberta
levelup/
  __init__.py           número da versão (__version__)
  db.py                 o coração: toda a lógica e o banco (missões, XP, chefes,
                        capangas, vila, conquistas, resumos, migrações, reset)
  backend.py            ponte entre o Python e o QML (propriedades, ações, sinais)
  xp.py                 dificuldades, curva de nível, ouro
  bosses.py             bestiário, vida dos chefes, capangas
  village_data.py       história, projetos e missões secundárias da vila
  achievements.py       as 50 conquistas
  report.py             relatório pro Claude (Documentos\Level UP)
  telegram_bot.py       o bot do Telegram (só biblioteca padrão do Python)
  single.py             trava de app único
  system.py             sons e abrir ao ligar o PC (a parte mais "Windows")
  inbox_reader.py       recados de um app do autor original (desligado aqui)
qml/                    telas e componentes. Theme.qml guarda cores e estilos
assets/                 ícone (.svg/.png/.ico), sons (.wav), texturas, imagens da vila
tests/                  testes automáticos (rodar_testes.py roda tudo)
packaging/              receita do .exe (levelup.spec), instalador (installer.iss),
                        texto da release (release.md)
.github/workflows/      o GitHub Actions que testa no Windows e monta o instalador
```

## Regras que não podem ser quebradas

1. **O progresso de quem usa nunca pode se perder.** Qualquer mudança na estrutura do banco precisa de uma migração nova no dicionário `MIGRATIONS` do `db.py`, subindo `SCHEMA_VERSION`. A migração tem que preservar os dados, e o app já faz backup do `.db` antes de migrar (não tire isso). Nunca apague nem recrie tabelas com dados.
2. **Totais nunca são guardados.** XP, níveis, ouro e dano no chefe são sempre calculados a partir do histórico (`xp_events`). Não crie colunas de "total".
3. **Excluir não apaga o passado.** Excluir missão ou skill só tira das telas (`archived`, `archived_at`). Resumos antigos, histórico e conquistas continuam iguais.
4. **O save fica fora da pasta do programa** (`%APPDATA%\LevelUP`). Reinstalar ou atualizar nunca pode mexer nele.
5. **Não mude as regras do jogo sem querer.** XP por dificuldade (10/25/50/100), curva de nível, chefes, capangas e ouro estão cobertos por testes. Se um teste de regra quebrar depois de uma mudança que não era sobre regra, o problema está na mudança, não no teste.
6. **Integrações nunca dão XP direto.** Bot, arquivos externos ou qualquer integração nova concluem ou enchem missões, pelo mesmo caminho de uma missão marcada na tela (`Backend._register`).
7. **Visual:** RPG medieval leve, combinando com a arte da vila. Sem fonte serifada. Textos com contraste mínimo WCAG AA (4,5:1). Cores ficam no `Theme.qml`.
8. **Tamanho mínimo da janela: 900x520.** Toda tela nova precisa caber nesse tamanho (diálogos altos rolam, veja o `GameDialog.qml`).
9. **Arquivos de texto sempre com `encoding="utf-8"`.** No Windows, sem isso o Python usa outra codificação e os emojis quebram.

## O que é específico do Windows

| Onde | O quê |
|---|---|
| `levelup/system.py` | Sons pelo `winsound` (o `PySide6-Essentials` não traz o módulo de som do Qt). "Abrir ao ligar" é o valor `LevelUP` em `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Rodando pelo código, usa o `pythonw.exe` pra não abrir a janela preta |
| `levelup/db.py`, `default_db_path` | Save em `%APPDATA%\LevelUP\levelup.db` |
| `levelup/report.py`, `documents_dir` | Pergunta a pasta Documentos pro sistema (acerta mesmo no OneDrive) |
| `levelup/backend.py`, `_short_home` | Mostra caminhos inteiros na tela (no Linux mostrava `~`) |
| `main.py` | Acha os arquivos pelo `sys._MEIPASS` quando empacotado, ícone na barra de tarefas (AppUserModelID), regrava o "abrir ao ligar" e grava o relatório quando o Windows avisa que vai desligar |
| `qml/Main.qml`, `Sidebar.qml`, `QuestsPage.qml` | Altura mínima 520 e um modo mais compacto abaixo de 600 |
| `levelup/inbox_reader.py` | Desligado: só liga com a variável `LEVELUP_INBOX` |

## Rodar pelo código

1. Instale o **Python 3.12** pelo [python.org](https://www.python.org/downloads/windows/) (64 bits). Na primeira tela do instalador, marque **"Add python.exe to PATH"**. Evite a versão da Microsoft Store e versões muito novas, que às vezes ainda não têm o PySide6.
2. No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python main.py
```

Rodando assim, o app usa o mesmo save do app instalado (`%APPDATA%\LevelUP`). Pra testar sem mexer no seu progresso, use um banco separado:

```powershell
$env:LEVELUP_DB = "$PWD\teste.db"
venv\Scripts\python main.py
```

## Testes

```powershell
venv\Scripts\python tests\rodar_testes.py
```

São uns 290 testes, incluindo um roteiro que usa o app como uma pessoa (`tests/roteiro_interface.py`: cliques, formulários, atalhos, janela no tamanho mínimo, reset). Detalhes:

- Os testes usam um banco inicial antigo (variável `LEVELUP_SEED=legacy`, ligada no topo de cada arquivo de teste). Não mude isso.
- Rodar perto da meia-noite pode dar falha falsa: alguns testes dependem do dia real.
- `tests/test_windows.py` cobre a parte do Windows. No Windows de verdade ele também grava e apaga uma entrada de teste no registro.
- Pra ver as telas que o roteiro visita: `$env:ROTEIRO_PRINTS = "C:\pasta"` antes de rodar `tests\roteiro_interface.py`.

Toda mudança deve vir com os testes rodando e, se for coisa nova, com teste novo.

## Montar o instalador

O jeito normal é deixar o GitHub fazer: a cada envio pro `main`, o GitHub Actions (`.github/workflows/windows.yml`) liga um Windows, roda os testes, monta o `LevelUP.exe`, confere que ele abre e carrega as telas, e monta o instalador. O resultado fica pra baixar na execução, na aba **Actions**.

Pra publicar uma versão:

1. Suba o número em `levelup/__init__.py` (1.X.Y: X pra novidade, Y pra correção) e escreva o que mudou em `packaging/release.md`.
2. Envie pro `main`.
3. Aba **Actions** > **Windows** > **Run workflow**, marque **Criar a release** e rode. A release nasce como **rascunho** (só o dono do repositório vê), com a tag `v1.X.Y` e o instalador anexado.
4. Em **Releases**, baixe o instalador do rascunho e teste. Se estiver tudo certo, clique em **Edit** > **Publish release**.

Pra montar no seu computador:

```powershell
venv\Scripts\python -m pip install "pyinstaller>=6.10"
venv\Scripts\pyinstaller packaging\levelup.spec --noconfirm
```

O app fica em `dist\LevelUP\` (a pasta inteira é o app, o `.exe` sozinho não roda). Pro instalador, instale o [Inno Setup 6](https://jrsoftware.org/isdl.php) e rode `iscc /DMyAppVersion=1.0.0 packaging\installer.iss`. O `installer.iss` precisa continuar salvo em UTF-8 com BOM, senão os acentos do instalador quebram.

## Variáveis úteis

- `LEVELUP_DB`: usa outro arquivo de banco
- `LEVELUP_SEED=legacy`: banco inicial antigo (só testes)
- `LEVELUP_REPORT_DIR`: outra pasta pro relatório
- `LEVELUP_SHOT=arquivo.png` e `LEVELUP_PAGE=0..4`: abre, tira um print da página e fecha
- `QT_QPA_PLATFORM=offscreen`: roda sem janela (testes)

## Como trabalhar numa mudança

1. Entenda o pedido e leia os arquivos envolvidos antes de mexer.
2. Mudança grande ou feature nova: mostre as decisões em aberto e as opções antes de escrever código.
3. Mudança no banco: migração + teste da migração com dados existentes.
4. Rode a suíte inteira.
5. Suba a versão e anote o que mudou em `packaging/release.md`.
