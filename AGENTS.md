# AGENTS.md — padrões do logos-cdi

Biblioteca pura de CDI (Contexts and Dependency Injection) hierárquico para Python 3.14+, com suporte a referências circulares. Sem CLI próprio, sem dependências de runtime.

## Ferramentas e comandos

- Gerenciador: **uv** (backend `uv_build`). Python `>=3.14` (ver `.python-version`).
- Instalar deps de dev: `uv sync --dev`
- Testes: `uv run pytest -q` (config em `pyproject.toml`: `testpaths = ["tests"]`, `pythonpath = ["src"]`)
- Build: `uv build --wheel --out-dir dist` (só wheel; `dist/` é ignorado no git)
- Publish local no Gemfury: `fury push dist/*` com `FURY_TOKEN` no ambiente

## Estrutura

```
src/logos_cdi/
├── abstract.py      # ABCs: AbstractContainer, AbstractContext, AbstractResource, AbstractReference
├── container.py     # Container: mapeia nome -> AbstractResource
├── context.py       # Context e ContextDecorator: hierarquia, lookup e referência fraca
├── application.py   # Application + AbstractModule (ponto de entrada, encadeia módulos)
├── resources.py     # Parameter (valor literal, resolve aninhados), Service (instancia classe/factory), Singleton (cache na Application), ContextSingleton (cache por contexto, resolve com o contexto corrente)
├── references.py    # Class, Reference, CurrentContext, Self, Method, Call, Decorated, Parent, Group
├── util.py          # safe_reference(): decorator ciclo-seguro para geradores
├── builder.py       # ContextBuilder: interface fluente add_<recurso> + build() -> parent.nested(Container)
├── error.py         # CDIException, ResourceNotFoundException, ContextExpiredError
└── skills/          # SKILL.md empacotados no wheel (dados sob o module root; uv_build não tem wheel-include)
    └── <slug>/SKILL.md
tests/               # um test_<modulo>.py por módulo + conftest.py com fixtures
```

- Skills do Vibe moram em `src/logos_cdi/skills/<slug>/SKILL.md` (dentro do pacote → entram no wheel) e são descobertas no projeto de desenvolvimento via `.agents/skills/` (symlink para o src, padrão aberto agentskills.io) e, em consumidores, via `logos collect:skills` para `.agents/skills/`. Consumidores leem com `importlib.resources.files('logos_cdi') / 'skills'` — não há SkillsModule na biblioteca. Ao adicionar skill nova, crie `src/logos_cdi/skills/<slug>/SKILL.md`.

## Convenções de código

- `from __future__ import annotations` no topo dos módulos; imports absolutos do pacote (`from logos_cdi.x import y`).
- Contratos em `abstract.py` como ABCs; implementações concretas nos demais módulos. Toda classe pública implementa uma ABC.
- Recursos implementam `resolve(context, name='anonymous')`; referências implementam `get(context, name)` e herdam `resolve` que delega a `get`.
- Módulos usam o `ContextBuilder` no `define_context`: `ContextBuilder(context).add_<recurso>(...).build()` (interface fluente; `build()` dá um `nested` no context pai com um `Container`).
- Nomes de recursos usan notação com ponto (`parameter.foo`); `Group` casa nomes com regex e expõe o grupo nomeado `(?P<name>...)`.
- Erros em `error.py`: `CDIException(message, container)` guarda `.container`; `ResourceNotFoundException(resource_name, container)` guarda `.resource_name`; `ContextExpiredError` sinaliza acesso a um `ContextDecorator` cujo alvo foi coletado.
- `CurrentContext(weak=True)` é o padrão e retorna um `ContextDecorator` fraco; `CurrentContext(weak=False)` retorna o contexto forte.
- `Service` aceita classe/factory direta, path string ou referência. Classes com `object.__new__` são expostas antes do `__init__` para suportar ciclos; classes com `__new__` próprio usam a construção normal. Factories podem retornar valores diretamente ou ser geradoras — a resolução é sempre decorada com `@safe_reference()`.
- `safe_reference()` usa `WeakKeyDictionary` + `ContextVar`; o valor retornado é o último `yield`.
- Tipagem com `typing` (`Any`, `Mapping`, `Optional`, `Iterable`, `Type`, `Union`). Checagem de erro curta pode ir na mesma linha (`if resource is None: raise ...`).
- **Line endings**: os fontes `.py` usam **CRLF** (padrão Windows). Preserve CRLF ao editar/criar arquivos Python.

## Testes

- pytest com classes `TestX` e métodos `test_*`; um arquivo `tests/test_<modulo>.py` por módulo.
- Fixtures compartilhadas em `tests/conftest.py` (`app`, `empty_context`, `context_with_param`).
- Cada mudança de comportamento precisa de teste novo em `tests/`; manter a contagem crescendo (hoje 191 testes).

## CI e publish (GitHub Actions)

- Workflow: `.github/workflows/ci.yml`. Roda em `container: ghcr.io/astral-sh/uv:python3.14-bookworm`, `actions/checkout@v7`.
- Job `test`: em push na `main` e em PRs — `uv sync --dev` + `uv run pytest -q`.
- Job `publish`: em tags `v*` (e `workflow_dispatch` manual) — build da wheel, instala o binário oficial do CLI `fury` (release `gemfury/cli` v1.0.0) e roda `fury push --yes --no-input dist/*` com o secret `FURY_TOKEN`.
- Pacote publicado no Gemfury privado da conta `logosophy`: leitura `https://pypi.fury.io/logosophy/`, upload `https://push.fury.io/logosophy/` (índice `fury` no `pyproject.toml`, `explicit = true`).
- **Não existe PyPI no GitHub Packages** — não tente publicar lá.

## Git e release

- Branch principal: `main`. Remotes: `origin` = GitHub (HTTPS), `bitbucket` = Bitbucket legado (SSH).
- Commits são assinados com SSH via 1Password (`commit.gpgsign=true`, `gpg.format=ssh`). No WSL a assinatura falha — use `git -c commit.gpgsign=false commit ...`.
- Release: bump de `version` no `pyproject.toml`, tag anotada `vX.Y.Z`, `git push origin main` e `git push origin vX.Y.Z` — a tag dispara o publish automático no Gemfury.

## Restrições

- Não adicione dependências de runtime (`dependencies = []` é proposital).
- Não crie CLI/entry point neste pacote.
- Não commite `dist/`, `.venv/`, caches (já no `.gitignore`).
