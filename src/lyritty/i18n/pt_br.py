PT_BR: dict[str, str] = {
    # player no terminal
    "tui.line": "linha",
    "tui.silent": "PRÉVIA SEM SOM",
    "tui.silent_fallback": "Continuando sem som.",
    "tui.calm": "menos movimento",
    "tui.estimated": "tempo das palavras estimado",
    "tui.unsaved": "não salvo",
    "tui.keys": "espaço tocar  ←/→ avançar  t tema  f filmar  y sincronizar  a/b repetir  ? ajuda  q sair",
    "tui.keys_sync": "SINCRONIZAR  enter marca linha  w palavra  backspace desfaz  -/= ritmo  ctrl+s salva  esc fim",
    "tui.volume": "Volume {n}%",
    "tui.muted": "Sem som",
    "tui.unmuted": "Com som",
    "tui.mark_a": "Início em {at}. Aperte b no final.",
    "tui.need_a": "Aperte a no início e depois b, pelo menos 0,3 s adiante.",
    "tui.loop": "Repetindo de {a} a {b}. Aperte l para limpar.",
    "tui.film": "Modo de filmagem. Esc para sair, r para outra tomada.",
    "tui.sync_done": "Todas as linhas têm tempo. Aperte ctrl+s para salvar.",
    "tui.saved": "{name} salvo",
    "tui.quit_unsaved": "Há alterações não salvas. Aperte ctrl+s para salvar ou q de novo para sair.",
    "tui.help": """Teclas do LyriTTY

Reprodução
  espaço           tocar / pausar
  ← →              avançar 5 s      shift: 1 s
  , .              avançar 0,1 s
  r                voltar ao início
  ↑ ↓  m           volume, mudo
  - =              velocidade (o tom acompanha)

Visual
  t / T            próximo tema / tema anterior
  v                liga / desliga o visualizador
  n                menos movimento

Trecho e filmagem
  a  b             marca início e fim e repete o trecho
  l                limpa a repetição
  f                modo de filmagem: só a letra, após a contagem
  esc              sai da filmagem ou da sincronização

Sincronização
  y                modo de sincronização
  enter            marca a linha indicada no tempo atual
  w                marca a próxima palavra da linha atual
  [ ]              mostra tudo 50 ms antes / depois
  backspace        desfaz        ctrl+y  refaz
  ctrl+s           salva o projeto

  ?                fecha esta ajuda     q  sair""",
    # rótulos de edição (menu desfazer)
    "edit.theme": "Trocar tema",
    "edit.tap": "Marcar linha",
    "edit.tap_word": "Marcar palavra",
    "edit.offset": "Ajuste geral",
    "edit.save": "Salvar",
}
