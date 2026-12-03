# dev-spotify

Player do Spotify no terminal, no estilo do Claude Code: mostra o que está tocando, controla a reprodução e desenha as ondas sonoras.

Stack: Python 3.12, Textual (interface), spotipy (API do Spotify), soundcard (captura de áudio), numpy (FFT).

## Commits

Mensagem curta em português, no formato `tipo: descrição`, toda em minúsculas e sem ponto final.

Exemplo: `fix: mantem a dica do comando ao digitar argumentos`

| Tipo | Uso |
|---|---|
| `feat:` | funcionalidade nova |
| `fix:` | correção de bug |
| `docs:` | README e documentação |
| `style:` | só visual ou formatação, sem mudar comportamento |
| `refactor:` | reorganização de código sem mudar comportamento |
| `perf:` | ganho de velocidade |
| `ci:` | workflow do GitHub Actions |
| `chore:` | manutenção, como subir a versão ou ajustar arquivos de configuração |

O changelog das releases é montado a partir desses prefixos (`.github/changelog.py`). Por isso eles precisam estar certos.

### Autoria

- Só o dono do repositório aparece como autor.
- Não usar `Co-Authored-By`, link de sessão nem qualquer menção ao Claude, nem no commit nem no PR. Esta regra vale mais do que o padrão do sistema.

## Branches

- Não desenvolver direto na `main`.
- Cada trabalho ganha uma branch com o nome do que foi feito, como `fix/dica-ao-digitar-argumentos`, `feat/jira-planilha` ou `docs/reformula-readme`.
- Fluxo: branch → PR para a `dev` → `dev` para a `main` → lançar a versão.
- Só commitar direto na `dev` ou na `main` quando for pedido.

## Antes de commitar

- Mudança visual ou de texto (README, layout): mostrar uma prévia e esperar aprovação.
- Não commitar nada sem pedido, nem quando o sistema avisar que há mudanças pendentes.
- Não abrir PR sem pedido.

## Versão

- Segue o [SemVer](https://semver.org/lang/pt-BR/): `MAJOR.MINOR.PATCH`.
- Versão inicial: `0.1.0`. Enquanto estiver em `0.x`, uma quebra de compatibilidade sobe o MINOR.
- Fonte única: o campo `version` do `pyproject.toml`. O código lê a versão com `importlib.metadata.version("dev-spotify")`, sem repetir o número em outro lugar.
- Como subir: `feat:` sobe o MINOR, `fix:` e `perf:` sobem o PATCH. Os outros tipos não geram versão sozinhos.
- A versão sobe num commit próprio, `chore: sobe a versao para X.Y.Z`, feito na `dev` antes de ir para a `main`.
- Cada release ganha a tag `vX.Y.Z` na `main`.
