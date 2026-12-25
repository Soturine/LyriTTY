# Guia do LyriTTY

O LyriTTY mostra letras no tempo da música: no terminal, num editor e em vídeos verticais. Tudo roda no seu computador.

**Sem instalar nada:** a [página](https://soturine.github.io/LyriTTY/pt-BR/) faz um vídeo simples no Chrome, no Edge ou no Firefox do computador: abra a música, escreva a letra, marque o tempo, escolha o visual e salve um MP4. A música e a letra não são enviadas. Este guia é sobre o programa, que faz mais.

## Instalar

Sem Python: baixe o zip portátil em [Releases](https://github.com/Soturine/LyriTTY/releases), descompacte e abra `LyriTTY Studio.exe`. Para exportar vídeo, rode uma vez `winget install Gyan.FFmpeg`.

Pelo código, você precisa do Windows 10 (o 11 ainda não foi testado), do Python 3.12 ou mais novo e do FFmpeg:

```powershell
winget install Gyan.FFmpeg
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[studio]"
.venv\Scripts\lyritty doctor
.venv\Scripts\lyritty studio
```

O `doctor` diz o que funciona no seu computador. A interface aparece em português se o Windows estiver em português; dá para trocar em Arquivo, Configurações.

## Seu primeiro vídeo

1. Abra o Studio e solte uma música nele. Se houver uma letra com o mesmo nome ao lado, ela abre junto.
2. Ainda não tem a letra? Use Arquivo, Colar letra. Uma linha por verso.
3. Ligue **Marcar ouvindo**, aperte Espaço para tocar e Enter quando cada linha começar.
4. Toque de novo para conferir. Arraste na fita a linha que estiver adiantada ou atrasada.
5. Escolha um tema em Visual.
6. Marque o trecho: I no início, O no fim.
7. Clique em Exportar. O LyriTTY mostra onde ficou o arquivo.

O **Tutorial**, na tela inicial e no menu Ajuda, acompanha esses passos dentro do Studio e avança conforme você termina cada um.

Para ver o visual sem usar seus arquivos, escolha Abrir o exemplo. Ele tem só a letra, sem som.

## Gravar a tela com o celular

1. Marque o trecho e ajuste contagem e formato em Peça. O formato 9:16 deixa a letra na proporção do vídeo vertical.
2. Aperte F11. A tela mostra só a letra e começa depois da contagem.
3. R começa outra tomada. Esc sai.

Sem o Studio, `lyritty film musica.mp3` faz o mesmo num terminal.

Para gravar melhor, diminua um pouco o brilho da tela, trave foco e exposição no celular e apague as luzes. Se aparecerem faixas se movendo, troque a taxa de quadros do celular. Exportar o vídeo dá mais qualidade; filmar dá o visual de tela de verdade.

## Letra no terminal do VS Code

![A letra se digitando em tamanho grande no terminal do VS Code, abaixo de um arquivo Python](../media/vscode-terminal.gif)

Abra o terminal do VS Code (Exibir, Terminal) e rode:

```powershell
lyritty film --demo --big                                      # o exemplo, sem som
lyritty film musica.mp3 --start 0:42 --end 0:57 --theme code-desk --big
lyritty film                                                   # pergunta tudo
```

Se o VS Code não achar o `lyritty`, escreva o caminho completo: `.venv\Scripts\lyritty.exe` na pasta do código, ou `lyritty.exe` na pasta portátil.

| Tecla | |
|---|---|
| R | nova tomada, com contagem |
| Espaço | pausa, toca |
| G | letras grandes ou normais |
| T | próximo tema |
| P, I | linha de progresso, título |
| Esc, Q | sai; o terminal volta como estava |

| Opção | |
|---|---|
| `--pre-roll 3` | ouvir três segundos antes do trecho |
| `--once` | parar no fim em vez de repetir |
| `--countdown 5` | mais tempo para chegar ao celular |
| `--layout full` | o formato do vídeo no meio; `beside` usa o painel inteiro |

**Com um clique.** Copie [examples/vscode/tasks.json](../../examples/vscode/tasks.json) para a pasta `.vscode` do seu projeto e escolha Terminal, Executar Tarefa. O VS Code pergunta se você confia na pasta antes de rodar qualquer tarefa. Para recomeçar, aperte R; rodar a tarefa de novo só mostra a que já está aberta.

**Enquadramento.** As letras grandes pedem um painel de umas 72 colunas. Ctrl+= e Ctrl+- mudam o tamanho de tudo; `terminal.integrated.fontSize`, nas suas configurações, muda só o terminal. Esconda a barra lateral com Ctrl+B e ligue o Não Perturbe, para nenhum aviso aparecer. Confira se não há arquivo, nome ou senha na tela.

**Três jeitos de fazer o vídeo**

1. **Celular.** Tela e mesa de verdade. Deixe o celular firme e grave o som junto, ou coloque a música depois, na edição.
2. **Gravador de tela**, como o OBS com captura de janela. Mais nítido, com o som do computador. Terminais desenham até uns 30 quadros por segundo.
3. **`lyritty render`.** Tempo exato e qualidade máxima, mas é o próprio vídeo, não a sua tela.

Se a letra vier antes do som, o que é comum com Bluetooth, aumente o atraso do som nas configurações do Studio.

## Vários trechos curtos da mesma música

Marque um trecho e use **Salvar trecho atual** em Trechos. Repita para cada um. Cada trecho pode ter tema, formato e transições próprios. **Exportar todos os trechos** faz um depois do outro; se um falhar, os outros continuam.

No terminal, um comando gera todos os trechos em dois temas:

```powershell
lyritty batch musica.lyritty.json -o trechos --theme neon-typewriter --theme amber-crt
```

## Pelo terminal

```powershell
lyritty play musica.mp3
lyritty film musica.mp3 --start 0:42 --end 0:57
lyritty sync musica.mp3 --lyrics letra.txt
lyritty render musica.mp3 --start 0:42 --end 0:57 -o clipe.mp4
lyritty render musica.mp3 --mute -o sem-som.mp4
lyritty overlay musica.mp3
```

O último mostra um endereço para usar no OBS, como fonte de navegador. Ele só funciona neste computador.

## Buscar letras

Use Arquivo, Buscar letra, ou `lyritty search --title "título" --artist "nome"`. O serviço, lrclib.net, pede que os programas digam como falar com quem busca. Escreva uma página ou e-mail seu em **Contato para buscas**, nas Configurações, ou na variável `LYRITTY_CONTACT`. Ele vai junto em cada busca, com o título e o artista. Enquanto estiver vazio, nada é enviado.

## Quando algo dá errado

| O que acontece | O que fazer |
|---|---|
| A reprodução pausou e avisa que o dispositivo de som parou de responder | Aperte play: ela continua dali, no dispositivo que estiver conectado |
| A letra aparece antes do som, comum com Bluetooth | Aumente **Atraso do som** nas Configurações. Não afeta os vídeos |
| Todas as linhas adiantadas ou atrasadas por igual | Aperte [ ou ] |
| As linhas vão se afastando da música | A letra foi marcada para outra gravação. Marque de novo |
| O FFmpeg não foi encontrado | `winget install Gyan.FFmpeg` e abra o LyriTTY de novo |
| O arquivo de áudio não foi encontrado | A música mudou de pasta. Use Localizar o áudio |
| Acentos errados | A letra está numa codificação antiga. Salve em UTF-8 |
| O Windows avisa que o editor é desconhecido | O programa ainda não é assinado |

## Direitos e privacidade

Encontrar uma música ou letra não dá direito de publicá-la. Confira se você tem permissão antes de postar.

Não há conta, telemetria nem envio de arquivos. Só a busca de letras usa a internet: ela envia título, artista e o contato que você definiu ao lrclib.net, quando você pede. O LyriTTY não baixa músicas e não funciona com serviços de streaming.
