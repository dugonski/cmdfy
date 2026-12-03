# dev-spotify

Player do Spotify no terminal: mostra o que está tocando, controla a reprodução e desenha as ondas sonoras em tempo real.

## Requisitos

- Python 3.11 ou mais novo e [uv](https://docs.astral.sh/uv/)
- Conta Spotify Premium (exigida pela Spotify para os comandos de reprodução)
- Spotify aberto em algum aparelho: o dev-spotify funciona como controle remoto

## Instalação

```bash
uv tool install git+https://github.com/dugonski/dev-spotify
```

## Configuração

1. Crie um app no [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
2. Em *Redirect URIs*, adicione `http://127.0.0.1:8888/callback` e marque *Web API*.
3. Copie o *Client ID* para `~/.config/dev-spotify/config.toml`:

```toml
client_id = "seu-client-id"
# audio_device = "BlackHole"   # opcional, para escolher de onde capturar o áudio
```

Na primeira execução o navegador abre para você autorizar. Depois o login fica salvo.

Para testar a interface sem Spotify:

```bash
dev-spotify --demo
```

## Uso

| Tecla | Ação |
|---|---|
| `espaço` | play/pause |
| `n` / `p` | próxima / anterior |
| `←` / `→` | volta / avança 10s |
| `+` / `-` | volume |
| `v` | alterna barras, onda e desligado |
| `/` | abre a caixa de comandos |
| `?` | mostra os atalhos |
| `↑` / `↓` | percorre o histórico de comandos |
| `Tab` | completa com o primeiro comando da lista |
| `q` | sai |

Comandos: `/next`, `/prev`, `/play`, `/pause`, `/search <termo>`, `/vol <0-100>`, `/seek <m:ss>`, `/shuffle`, `/like`, `/device [número]`, `/vis barras|onda|off`, `/help`, `/quit`. Texto sem `/` vira busca. O histórico de comandos fica salvo em `~/.config/dev-spotify/historico` e continua disponível na próxima vez que você abrir o dev-spotify.

## Layout

A tela se adapta ao tamanho da janela. Em janelas médias ou baixas, o cartão da faixa e a capa encolhem. Em janelas estreitas, a capa some e o texto longo é cortado com `…`. Em janelas muito baixas, as ondas somem e ficam só a faixa, o progresso e o comando.

## Capa e cores

A capa do álbum aparece em pixel art ao lado da faixa, e as cores das ondas são tiradas dela: cada música ganha a sua paleta. Para as cores aparecerem certas, use um terminal com suporte a cores reais (Windows Terminal, iTerm2, a maioria dos terminais do Linux).

## Visualizador

O dev-spotify captura o áudio que sai nos alto-falantes e calcula o espectro com FFT. Quando a música toca em outro aparelho (celular, caixa de som, TV), o computador fica em silêncio e o dev-spotify troca sozinho para uma animação simulada, com andamento próprio para cada faixa. Assim que volta a ter som no computador, a captura real assume de novo. O canto superior direito mostra qual das duas está ativa.

| Sistema | O que precisa |
|---|---|
| Linux | PulseAudio ou PipeWire (já funciona) |
| Windows | nada a mais (loopback WASAPI) |
| macOS | [BlackHole](https://github.com/ExistentialAudio/BlackHole) + um dispositivo de saída múltipla, e `audio_device = "BlackHole"` na configuração |

Use `dev-spotify --sem-audio` para forçar a simulação.

## Desenvolvimento

```bash
uv sync
uv run dev-spotify --demo
uv run pytest
```
