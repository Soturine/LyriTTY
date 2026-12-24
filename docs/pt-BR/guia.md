# Guia do LyriTTY

O LyriTTY mostra letras no tempo da música: no terminal, num editor e em vídeos verticais. Tudo roda no seu computador.

## Instalar

Você precisa do Windows 10 ou 11, do Python 3.12 ou mais novo e, para exportar vídeo, do FFmpeg.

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

Para gravar melhor, diminua um pouco o brilho da tela, trave foco e exposição no celular e apague as luzes. Se aparecerem faixas se movendo, troque a taxa de quadros do celular. Exportar o vídeo dá mais qualidade; filmar dá o visual de tela de verdade.

## Vários trechos curtos da mesma música

Marque um trecho e use **Salvar trecho atual** em Trechos. Repita para cada um. Cada trecho pode ter tema, formato e transições próprios. **Exportar todos os trechos** faz um depois do outro; se um falhar, os outros continuam.

No terminal, um comando gera todos os trechos em dois temas:

```powershell
lyritty batch musica.lyritty.json -o trechos --theme neon-typewriter --theme amber-crt
```

## Pelo terminal

```powershell
lyritty play musica.mp3
lyritty play musica.mp3 --film --start 0:42 --end 0:57
lyritty sync musica.mp3 --lyrics letra.txt
lyritty render musica.mp3 --start 0:42 --end 0:57 -o clipe.mp4
lyritty render musica.mp3 --mute -o sem-som.mp4
lyritty overlay musica.mp3
```

O último mostra um endereço para usar no OBS, como fonte de navegador. Ele só funciona neste computador.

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

Não há conta, telemetria nem envio de arquivos. Só a busca de letras usa a internet: ela envia título e artista ao lrclib.net quando você pede. O LyriTTY não baixa músicas e não funciona com serviços de streaming.
