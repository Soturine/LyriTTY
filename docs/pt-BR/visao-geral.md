# LyriTTY — visão geral em português

**Estado em 03/11/2026: planejamento e documentação.** Ainda não existe aplicativo funcional neste repositório. O README principal e as especificações técnicas estão em inglês para facilitar contribuições e portfólio internacional; este documento apresenta a visão em PT-BR.

## O que é?
LyriTTY vem de *Lyrics + TTY*, expressão histórica para terminais de texto. A inspiração é a tendência de letras de música aparecendo com efeito de digitação no terminal, comum no TikTok. A proposta não é fazer só um script com `print()`/`sleep()`: é criar um aplicativo de verdade, fácil de usar, que sincroniza letras com áudio local, mostra animações no terminal e, posteriormente, cria vídeos verticais.

**Frase de identidade:** *Where lyrics come alive.*

## Três modos
- **Terminal:** ouvir um arquivo local e acompanhar versos sincronizados, trocar temas, pausar e avançar.
- **Creator:** futuramente importar música e letra, corrigir os tempos em editor visual e exportar MP4 9:16.
- **Developer:** utilizar CLI, presets configuráveis e renderização automatizada.

## Fluxo para usuários comuns
1. Abrir o programa.
2. Arrastar MP3 ou WAV local.
3. Importar LRC, escrever letra original ou buscar opcionalmente no LRCLIB.
4. Escolher um tema (terminal clássico, typewriter neon, karaoke minimalista).
5. Conferir sincronização; ajustar atrasos se necessário.
6. Reproduzir ou exportar vídeo.

Na versão final distribuída, a pessoa **não deveria precisar instalar Python nem editar código**; isso ainda depende de testes reais de empacotamento e distribuição. O funcionamento com arquivos locais será offline-first.

## Conceito de engenharia
A posição real de áudio governa um motor de sincronização por tempo absoluto. O terminal e a geração de quadros de vídeo consultam o mesmo estado, evitando lógica duplicada e acúmulo de atraso de `sleep()`. A interface gráfica futura também usará o mesmo modelo. Testes para pausa, seek, caracteres acentuados, timestamps duplicados, precisão e MP4 serão partes essenciais do produto.

## Tecnologias previstas
Python inicialmente; Textual/Rich no terminal; PySide6 no desktop futuro; FFmpeg para MP4; arquivos LRC; pytest para qualidade. Modelos de IA e integração com plataformas externas **não fazem parte do MVP**. Essas escolhas dependem de protótipos, licenças e benchmarks.

## Versões planejadas
- v0.1 terminal com player local, três temas, LRC e controles.
- v0.2 sincronização mais robusta e busca online opcional.
- v0.3 exportação de vídeos vertical e testes A/V.
- v0.4 editor visual e instalador Windows.
- v0.5 presets, lote, overlays e estudo de IA opcional.

## Concorrentes pesquisados
[sptlrx](https://github.com/raitonoberu/sptlrx), [terminal-lyrics](https://github.com/mgtaco/terminal-lyrics), [LRCGET](https://github.com/tranxuanthang/lrcget), [AutoKaraoke](https://github.com/GiacoBot/AutoKaraoke), [KaraokAI](https://github.com/Fiston-pro/karaokAI), [music-tui](https://github.com/WindustH/music-tui), [tiktok-terminal-lyrics](https://github.com/TonyKun7/tiktok-terminal-lyrics), além de [VHS](https://github.com/charmbracelet/vhs) como ferramenta de demonstração. Esses softwares já têm recursos avançados, portanto **não podemos afirmar que nosso projeto será inédito ou superior sem comparações práticas**. O diferencial a testar é um fluxo integrado, estético, fácil e repetível de terminal para vídeo.

## Portfólio
Um script viral isolado seria projeto pequeno. Um aplicativo instalável, acessível, com demonstração real, motor testado e MP4 validado pode ser um excelente projeto intermediário. O que comprovará qualidade serão executáveis, testes, logs, métricas e usabilidade — não apenas documentação.

## Cuidados
Não distribuir músicas/letras protegidas sem autorização. Vídeos para TikTok precisam dos direitos correspondentes. Não capturar áudio de Spotify ou contornar restrições de plataforma. Respeitar políticas da API LRCLIB. Só usar músicas originais/licenciadas nos exemplos do repositório. As metas de precisão discutidas (como 50ms em testes controlados) são **objetivos**, não números já alcançados.

Consulte o [README](../../README.md), [requisitos](../product/requirements.md), [arquitetura](../architecture/system-design.md), [pesquisa](../research/competitive-landscape.md), [testes](../engineering/quality-strategy.md) e [roadmap](../product/roadmap.md).
