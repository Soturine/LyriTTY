<div align="center">

<img src="docs/media/icon.png" width="72" alt="">

# LyriTTY

**Letras que se digitam sozinhas no tempo da música.**<br>
No terminal, num editor e em vídeos verticais prontos para postar.

**[Teste no navegador](https://soturine.github.io/LyriTTY/pt-BR/)** &nbsp;|&nbsp; [Baixar](https://github.com/Soturine/LyriTTY/releases) &nbsp;|&nbsp; [Guia de uso](docs/pt-BR/guia.md) &nbsp;|&nbsp; [Como foi feito](#como-foi-feito) &nbsp;|&nbsp; [Novidades](CHANGELOG.md) (em inglês) &nbsp;|&nbsp; [English](README.md)

<img src="docs/media/studio.pt-BR.png" width="900" alt="O Studio: a letra à esquerda, a prévia do vídeo vertical no centro, a galeria de temas à direita e a fita com a onda do som embaixo">

</div>

## O que é

O LyriTTY pega uma música que você tem e a letra dela, e mostra cada verso no momento em que ele é cantado, letra por letra, como alguém digitando num terminal. Você escolhe o visual, marca o trecho e filma a tela ou exporta o vídeo pronto.

É um programa para Windows feito em Python. Ele roda no seu computador, sem conta, sem marca-d'água e sem enviar seus arquivos.

## Para que serve

- **Postar um refrão.** Faça um clipe 9:16 para Reels, Shorts ou TikTok com uma música que você possa usar.
- **Lançar sua própria música.** Transforme uma música em vários clipes com letra, cada um com um visual, de uma vez.
- **Filmar sua mesa.** Toque a letra no terminal do VS Code, ao lado do código, e grave com o celular.
- **Transmitir ao vivo.** Mostre a letra sincronizada no OBS.
- **Cantar junto.** Toque a música no terminal, como num karaokê.

<img src="docs/media/vscode-terminal.gif" width="800" alt="O VS Code com um arquivo Python aberto; no terminal, embaixo, a letra se digita em tamanho grande">

*`lyritty film --demo --theme code-desk --big` no terminal do VS Code.*

## O que ele faz

<table>
<tr>
<td width="270" valign="top"><img src="docs/media/vertical.gif" width="250" alt="Um vídeo vertical exportado no visual Classic Terminal, com a letra digitada e barras que seguem o som"></td>
<td valign="top">

**Marca a letra de ouvido.** Aperte Enter quando cada linha começar e W para cada palavra. Depois arraste as linhas sobre a onda do som para ajustar. Tudo pode ser desfeito.

**Lê o que você já tem.** MP3, WAV, FLAC e OGG; outros áudios pelo FFmpeg. LRC, LRC com palavras, SRT, WebVTT, ASS e texto simples.

**Exporta o vídeo pronto.** Vertical, quadrado, horizontal ou no tamanho que você quiser, em MP4, WebM, GIF, imagens PNG ou com fundo transparente. Com ou sem som.

**Faz vários clipes de uma vez.** Salve trechos da música e exporte todos, cada um com seu visual.

**Bom para filmar.** O modo de filmagem mostra só a letra, faz uma contagem e repete o trecho até sair uma tomada boa.

**Ensina a usar.** Um tutorial dentro do Studio acompanha o seu primeiro vídeo.

**Funciona em scripts.** Cada etapa tem um comando, códigos de saída estáveis e `--json`.

**Fala** português do Brasil e inglês. Funciona pelo teclado, com alto contraste e movimento reduzido.

</td>
</tr>
</table>

São dez visuais, e todos podem ser editados, salvos e compartilhados como arquivo:

<img src="docs/media/themes.png" alt="Os dez temas: Classic Terminal, Neon Typewriter, Minimal Karaoke, Amber CRT, High Contrast, Retro DOS, Paper Tape, Cold Boot, Code Desk e Late Edition">

## Comece

**No navegador.** A [página](https://soturine.github.io/LyriTTY/pt-BR/) cria um vídeo simples com a sua música: escolha o arquivo, marque o tempo, escolha o visual e salve um MP4. A música e a letra ficam no seu computador. Ela faz vídeos no Chrome, no Edge e no Firefox do computador; o Safari e os celulares ainda não foram testados. O programa para Windows faz mais.

**Sem Python.** Baixe o zip portátil em [Releases](https://github.com/Soturine/LyriTTY/releases), descompacte e abra `LyriTTY Studio.exe`. O Windows pode avisar que o programa não é assinado. Para exportar vídeo, instale também o FFmpeg:

```powershell
winget install Gyan.FFmpeg
```

**Pelo código**, com Python 3.12 ou mais novo:

```powershell
git clone https://github.com/Soturine/LyriTTY
cd LyriTTY
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[studio]"
lyritty doctor
```

O `doctor` diz o que funciona no seu computador e como resolver o que não funciona.

| Para | Rode |
|---|---|
| Abrir o editor | `lyritty studio` |
| Ver agora, sem música | `lyritty film --demo` |
| Tocar uma música (acha `musica.lrc` ao lado) | `lyritty play musica.mp3` |
| Repetir um refrão em letras grandes, para filmar | `lyritty film musica.mp3 --start 0:42 --end 0:57 --big` |
| Exportar esse refrão em vídeo vertical | `lyritty render musica.mp3 --start 0:42 --end 0:57 -o clipe.mp4` |
| Marcar o tempo de um texto simples | `lyritty sync musica.mp3 --lyrics letra.txt` |

O [guia de uso](docs/pt-BR/guia.md) explica como filmar com o celular, usar no VS Code, fazer vários clipes, usar no OBS e resolver problemas.

## Como foi feito

O terminal, o Studio e o vídeo exportado nunca decidem sozinhos o que mostrar. Eles perguntam a uma única função: *neste milissegundo, o que está na tela?* A resposta depende só da letra, do tema e do tempo. Por isso os três concordam, e um quadro exportado pode ser testado.

```mermaid
flowchart LR
  A[Música] --> D[Decodificador] --> P[Relógio do tocador]
  L[Letra pronta ou marcada] --> T[Linha do tempo em ms]
  T --> E{{"evaluate(timeline, motion, t)"}}
  P -- t ao tocar --> E
  F[Número do quadro / fps] -- t ao exportar --> E
  E --> TUI[Terminal]
  E --> Q[Um só pintor Qt]
  Q --> S[Prévia do Studio]
  Q --> V[FFmpeg] --> M[Vídeo]
```

Alguns dos problemas resolvidos:

| Problema | O que o LyriTTY faz | Código |
|---|---|---|
| A placa de som toca com atraso, então um cronômetro comum se afasta do que se ouve | Calcula a posição pelo que o dispositivo recebeu para tocar e quando. Se ele para, a letra espera | [player.py](src/lyritty/audio/player.py) |
| O vídeo tem de ser igual à prévia | O mesmo pintor desenha os dois, e um teste compara os pixels | [painter.py](src/lyritty/render/painter.py) |
| "Digitar" acentos, emoji ou árabe por código quebra as letras | Trabalha com grafemas inteiros e texto já formado | [evaluator.py](src/lyritty/motion/evaluator.py) |
| Queda ou disco cheio na hora de salvar | Escreve ao lado e troca de uma vez. O trabalho não salvo é oferecido de novo | [files.py](src/lyritty/storage/files.py) |
| Projetos e letras de outras pessoas não são confiáveis | Leitura rígida com limites. Sem código, sem shell, e nenhum caminho sai do pacote | [codec.py](src/lyritty/domain/codec.py) |
| Uma exportação que falhou não pode parecer pronta | Confere o arquivo com o ffprobe antes de dar o nome final | [pipeline.py](src/lyritty/render/pipeline.py) |

**Medido** num notebook (Ryzen 5 7535HS, sem codificar pela placa de vídeo): exporta 1080×1920 de 47 a 75 quadros por segundo, e o relógio do tocador fica a no máximo 6 ms de uma linha reta. No arquivo exportado, o som fica a até 5 ms do lugar e a linha aparece no quadro exato. [Métodos e limites](docs/engineering/measurements.md) (em inglês).

**Testado** por mais de 600 testes automáticos: unidade, terminal, Studio e exportações reais do FFmpeg conferidas quadro a quadro. Outra ferramenta quebra as regras de propósito, uma por vez, para ver se algum teste percebe.

Python 3.12, Qt (PySide6), Textual, NumPy, miniaudio, PortAudio e FFmpeg. As razões de cada escolha estão nas [decisões](docs/architecture/decisions.md), e o resto da documentação técnica está ligado no [README em inglês](README.md#how-it-is-built).

## Estado

A versão 0.6.0rc2 é uma candidata a lançamento, usada e testada no Windows 10. Os testes também passam no Linux, num contêiner sem janela nem som. Ela ainda não foi testada num computador que nunca teve Python, no Windows 11, num Linux com área de trabalho ou no macOS, nem com outras pessoas. Ela não descobre o tempo das palavras ouvindo a música: ele vem do arquivo, da sua marcação ou de uma estimativa identificada como estimativa. A lista completa está nas [lacunas](docs/engineering/gaps.md) (em inglês).

## Direitos e privacidade

Ter uma música ou achar a letra dela não dá direito de publicá-las. Confira se você tem permissão antes de postar. O LyriTTY não baixa músicas e não funciona com serviços de streaming. Tudo o que aparece nesta página usa uma letra escrita para o projeto e um ruído de teste gerado.

Não há telemetria. Só a busca de letras usa a internet, quando você pede: ela envia o título, o artista e o contato que você definiu ao [lrclib.net](https://lrclib.net/docs). Sem um contato, nada é enviado.

## Licença

[Apache License 2.0](LICENSE). Copyright 2026 Soturine. Qt, Textual e os outros componentes mantêm suas próprias licenças, listadas no `THIRD_PARTY_NOTICES.txt` de cada versão.
