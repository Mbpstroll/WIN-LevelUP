# Level UP para Windows

Antes de qualquer mudança, leia o `DESENVOLVER.md`: ele explica o projeto, as regras que não podem ser quebradas (principalmente: o progresso de quem usa nunca pode se perder, então mudança no banco só com migração) e como testar.

Resumo rápido:
- Python + PySide6 + QML, banco SQLite. Alvo: Windows (o código também roda no Linux pra testes).
- Testes: `python tests/rodar_testes.py` (com `QT_QPA_PLATFORM=offscreen` fora de uma sessão com tela).
- Feature nova ou mudança grande: mostre as decisões e as opções antes de codar.
- Responda em português do Brasil.
