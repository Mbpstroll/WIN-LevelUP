# Level UP para Windows

Um app de produtividade que transforma a vida real num RPG. Cada missão feita dá XP pra uma skill e pro nível do seu personagem, tira vida do chefe da semana e rende ouro pra reconstruir a vila de Pedravale.

Tudo fica guardado no seu computador. Não precisa de conta nem de internet (só o bot do Telegram, que é opcional, usa conexão).

> **Versão beta.** Esta é a primeira versão para Windows, convertida a partir do Level UP original, feito para Linux Mint (baseada na v1.21.1). Pode ter detalhes que ainda não apareceram nos testes. Se achar algum problema, conte em [Issues](https://github.com/Mbpstroll/WIN-LevelUP/issues).

## O que tem no app

- **Skills:** Corpo 💪, Mente 📘, Alma 🕯️, Criativo 🎨 e Programação 💻, cada uma com nível próprio. Dá pra renomear, excluir e criar as suas.
- **Missões:** únicas, diárias (escolhendo os dias da semana) e semanais, em 4 dificuldades (Fácil 10 XP, Médio 25, Difícil 50, Épico 100). Uma missão pode dar XP pra mais de uma skill e pode ser feita em partes (ex: "Ler 10 páginas" em 4/10).
- **Chefe da semana:** sorteado toda segunda, com a vida ajustada ao seu ritmo. O XP das missões vira dano.
- **Capangas:** um inimigo por dia útil. Derrotado, dá ouro. Se fugir à meia-noite, cura o chefe.
- **Vilarejo de Pedravale:** o ouro vai pros pedidos da vila, que contam uma história de 16 capítulos.
- **Bestiário, conquistas e títulos:** 50 conquistas com medalhas de Ferro a Diamante.
- **Resumo semanal, gráficos de evolução e radar de atributos.**
- **Bot do Telegram:** marque missões pelo celular, longe do computador.
- **Relatório pro Claude:** um arquivo com o resumo do seu progresso pra pedir sugestões de missões quando sua rotina mudar.

O app já vem com 12 missões de exemplo. A primeira missão única, "Ajustar as missões pra sua rotina", é um convite pra você editar, excluir e criar as suas.

## Como instalar

1. Na página de [Releases](https://github.com/Mbpstroll/WIN-LevelUP/releases), baixe o arquivo `LevelUP-Setup-X.Y.Z.exe` da versão mais nova.
2. Abra o arquivo. **O Windows provavelmente vai mostrar uma tela azul dizendo "O Windows protegeu o computador".** Isso acontece com qualquer programa que não tem uma assinatura digital paga, não quer dizer que tem vírus. Clique em **Mais informações** e depois em **Executar assim mesmo**.
3. Siga o instalador. Ele pergunta se você quer um atalho na área de trabalho e se o Level UP deve abrir sozinho quando você liga o computador.
4. Pronto. O Level UP fica no Menu Iniciar.

O instalador não pede senha de administrador: ele instala só pro seu usuário.

Se o antivírus reclamar do instalador, é o mesmo caso do aviso azul. O código está todo aqui no repositório, e o instalador é montado automaticamente pelo GitHub (veja a aba Actions).

## Atualizar

Baixe o instalador da versão nova e instale por cima. Se o Level UP estiver aberto, o instalador fecha ele. **Seu progresso não se perde**: ele fica numa pasta separada do programa, e o app faz um backup automático antes de qualquer mudança no banco.

## Desinstalar

Configurações do Windows > Aplicativos > Level UP > Desinstalar.

Desinstalar **não apaga seu progresso**, pra você poder reinstalar depois. Se quiser apagar tudo mesmo, apague também a pasta `%APPDATA%\LevelUP` (cole esse endereço na barra do Explorador de Arquivos).

## Onde ficam as coisas

| O quê | Onde |
|---|---|
| O programa | `%LOCALAPPDATA%\Programs\LevelUP` |
| Seu progresso (o save) | `%APPDATA%\LevelUP\levelup.db` |
| Backups automáticos | Na mesma pasta do save |
| Relatório pro Claude | `Documentos\Level UP\relatorio-claude.md` |

Pra abrir uma dessas pastas, cole o endereço (com os `%`) na barra do Explorador de Arquivos.

**Levar o progresso pra outro computador:** feche o Level UP, copie o `levelup.db` pra mesma pasta no outro computador (com o Level UP já instalado e fechado) e abra.

## Começar do zero

Configurações > ⚠️ Zona de perigo > Resetar progresso. O app volta pro estado da instalação, mas guarda antes uma cópia do save na mesma pasta (`levelup.backup-antes-reset-DATA.db`) e mantém seu nome, o som e a conexão com o Telegram.

## Bot do Telegram (opcional)

Cada pessoa cria o próprio bot. Leva uns 2 minutos:

1. No Telegram, procure por **@BotFather** (é o bot oficial do Telegram, com o selo azul).
2. Mande `/newbot`. Ele pede um nome (qualquer um, ex: "Meu Level UP") e um nome de usuário, que precisa terminar em `bot` (ex: `fulano_levelup_bot`).
3. Ele responde com um código grande, tipo `123456789:ABCdef...`. Esse é o token. **Não compartilhe com ninguém.**
4. No Level UP: Configurações > 📱 Bot do Telegram, cole o token e clique em **Conectar**.
5. No celular, abra o seu bot e mande `/start`. O primeiro chat que fizer isso fica preso ao bot, qualquer outra pessoa é ignorada.

Pronto: o teclado do bot tem um botão por skill, "📋 Hoje", "⚔️ Chefe" e "↩️ Desfazer". Tocar numa missão conclui, e ela conta no horário em que você mandou a mensagem, mesmo com o computador desligado (o Telegram guarda as mensagens por até 24 horas e o app busca quando abrir).

## Relatório pro Claude

O Level UP grava um arquivo `relatorio-claude.md` na sua pasta Documentos, dentro de `Level UP`, sempre que abre, na virada do dia e quando fecha. Ele resume seu progresso das últimas semanas: skills, missões, horários em que você mais rende, diárias que você mais pula, chefes.

Quando sua rotina mudar (emprego novo, férias, faculdade), anexe esse arquivo numa conversa com o Claude, conte como ficou a rotina e peça sugestões de missões. Nas Configurações tem um atalho pra abrir a pasta.

## Tela pequena

O app funciona a partir de uma janela de 900x520. Em notebook com tela pequena (1366x768) e a escala do Windows em 125% ou mais, ele usa uma versão mais compacta da barra lateral e da tela de Missões pra caber. Se ainda assim ficar apertado, maximize a janela.

## Problemas conhecidos

- **Emojis:** o Windows desenha os emojis de um jeito diferente do Linux, então alguns ícones podem ter outro tamanho ou alinhamento.
- **Sons:** se dois sons tocarem quase juntos (ex: completar uma missão que dá level up), o segundo corta o primeiro.
- **Desligar com o app aberto:** o relatório pro Claude tenta se atualizar quando o Windows avisa que vai desligar, mas se não der tempo, ele se atualiza na próxima vez que o app abrir. Seu progresso nunca depende disso.
- **Idioma:** o app é só em português.

## Pra quem quer mexer no código

O app é feito em Python + PySide6 + QML, com um banco SQLite. O guia [DESENVOLVER.md](DESENVOLVER.md) explica como rodar pelo código, como o projeto é organizado, as regras que não podem ser quebradas e como montar o instalador. Ele também foi escrito pra você entregar ao Claude (ou outra IA) e pedir mudanças.

## Licença

[GPL-3.0](LICENSE). Você pode usar, estudar, modificar e redistribuir o Level UP, inclusive versões modificadas, desde que elas também sejam distribuídas com o código aberto e sob a mesma licença.

Criado por Miguel Borges.
