---
name: logos-cdi-patterns
description: Load for logos-cdi usage conventions and project rules — dotted resource names, the built-in 'application' resource, ResourceNotFoundException handling, module ordering, packaging with uv and publishing to the private Gemfury index.
---

# logos-cdi: padrões e convenções

## Nomenclatura de recursos

- Use nomes com **ponto** para agrupar conceitualmente: `'parameter.foo'`, `'db.host'`, `'service.node'`.
- O recurso `'application'` sempre existe e aponta para a própria `Application` (`Parameter(self)`).

## Erros

```python
from logos_cdi.error import CDIException, ResourceNotFoundException

try:
    app.get('inexistente')
except ResourceNotFoundException as e:
    e.resource_name  # 'inexistente'
    e.container      # o contexto de resolução onde a busca falhou
```

- `CDIException(message, container)` é a base e guarda `.container`.

## Módulos

- `AbstractModule.define_context(context)` recebe e retorna um `AbstractContext` — quase sempre `context.nested(Container({...}))`.
- Ordem importa: módulos posteriores sombreiam os anteriores (ver skill `logos-cdi-decorating`).

## Projeto (build/test/publish)

- Gerenciado com **uv**; Python `>=3.14`; sem dependências de runtime.
- Testes: `uv run pytest -q` (191 testes; adicione testes em `tests/test_<modulo>.py` para cada mudança).
- Build só de wheel: `uv build --wheel --out-dir dist`.
- Publish no **Gemfury privado** da conta `logosophy` (`pypi.fury.io/logosophy/`): no CI via `fury push` com `FURY_TOKEN`; local com `fury push dist/*`. O índice `fury` está no `pyproject.toml` (`explicit = true`).
- Release: bump em `version`, tag `vX.Y.Z`, push — a tag dispara o publish automático no GitHub Actions.
- Veja `AGENTS.md` na raiz para convenções de código e git (line endings CRLF nos `.py`, commits assinados com SSH/1Password).

## Instalação como dependência (projeto consumidor)

```toml
[tool.uv.sources]
logos-cdi = { index = "fury" }

[[tool.uv.index]]
name = "fury"
url = "https://pypi.fury.io/logosophy/"
explicit = true
```

```bash
pip install logos-cdi --index-url https://<usuario>:<api-token>@pypi.fury.io/logosophy/
```
