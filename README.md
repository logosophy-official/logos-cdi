# logos-cdi

Biblioteca de **Injeção de Dependência com Contextos Hierárquicos** (CDI — Contexts and Dependency Injection) para Python 3.14+.

Permite organizar recursos (parâmetros, serviços, referências) em contextos aninhados, com resolução preguiçosa e suporte a referências circulares (auto referência em grupos e em serviços).

É uma biblioteca pura — sem CLI. Um projeto separado pode usar o `logos-cdi` como dependência para expor uma interface de linha de comando.

## Instalação

A partir do registro privado do Gemfury (`pypi.fury.io/logosophy/`):

```bash
# pip
pip install logos-cdi \
  --index-url https://<usuario>:<api-token>@pypi.fury.io/logosophy/

# uv — no pyproject.toml do projeto consumidor:
# [tool.uv.sources]
# logos-cdi = { index = "fury" }
# [[tool.uv.index]]
# name = "fury"
# url = "https://pypi.fury.io/logosophy/"
# explicit = true
uv add logos-cdi==0.9.1
```

O `<api-token>` é o token da conta em Settings > Tokens no painel do Gemfury.

Ou do PyPI público, se publicado lá:

```bash
uv add logos-cdi
# ou
pip install logos-cdi
```

Requer Python >= 3.14. Sem dependências externas.

## Publicação

O publish é feito pelo **GitHub Actions** (`.github/workflows/ci.yml`) ao criar uma tag `v*` (ex: `v0.1.0`). O job `publish` usa o CLI `fury` com o secret `FURY_TOKEN` (API token do Gemfury), sem token no código.

```bash
git tag v0.1.0
git push origin v0.1.0   # dispara o publish para https://push.fury.io/logosophy/
```

Publish manual local (requer API token do Gemfury em `FURY_TOKEN`):

```bash
uv build --wheel
fury push dist/*
# ou com uv:
uv publish --index fury --username <usuario> --password <api-token> dist/*
```

## Exemplo rápido

```python
from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.builder import ContextBuilder
from logos_cdi.references import Reference, Group


class SampleModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return ContextBuilder(context) \
            .add_parameter('parameter.foo', 'foo') \
            .add_reference('parameter.bar', 'parameter.foo') \
            .add_group('parameter.group', r'parameter\.(?P<name>.*)') \
            .build()   # dá um nested no context pai com um Container dos recursos


app = Application(modules=[SampleModule()])

print(app.get('parameter.foo'))    # 'foo'
print(app.get('parameter.bar'))    # 'foo' (resolvido via referência)
print(app.get('parameter.group'))  # {'foo': 'foo', 'bar': 'foo', 'group': {...}}
print(app.get('application'))      # a própria Application
print(app.get('context'))          # ContextDecorator fraco para o contexto atual
```

A `Application` registra por padrão os recursos `application` (ela mesma) e `context` (`CurrentContext()`). Por padrão, `CurrentContext()` injeta um `ContextDecorator` que delega para o contexto por meio de uma referência fraca. Use `CurrentContext(weak=False)` quando precisar da referência forte e da identidade do contexto original.

O `parameter.group` inclui **auto referência circular**: `group['group'] is group`.

### Serviço com auto referência

```python
from logos_cdi.references import Self
from logos_cdi.resources import Service

class Node:
    def __init__(self, ref):
        self.ref = ref   # recebe a própria instância (ciclo seguro)

# 'node': Service('meu_modulo.Node', {'ref': Self()})
# app.get('node').ref is app.get('node')  →  True
```

O `Service` aceita uma classe ou factory direta, um path string ou uma `AbstractReference`. Para classes que usam `object.__new__`, ele cria a instância, a expõe via `yield` antes de chamar `__init__` e só então injeta os parâmetros. Isso permite que `Self()` (ou referências circulares entre serviços) recebam a instância parcial durante a resolução. Classes com `__new__` customizado — incluindo vários tipos built-in — usam a construção normal `factory(**parameters)`, preservando `__new__` e `__init__`; nesse caminho não há instância parcial para quebrar ciclos.

Factories recebem uma callable lazy que resolve os parâmetros sob demanda. Uma factory comum tem seu retorno usado como resultado; uma factory geradora é consumida e o último `yield` é retornado, permitindo expor valores parciais durante ciclos. Um resultado final `None` é inválido e levanta `ValueError`.

### Singleton

```python
from logos_cdi.resources import Singleton

# 'db': Singleton('meu_modulo.Database', {'dsn': Reference('db.dsn')})
# app.get('db') is app.get('db')  →  True (mesma instância sempre)
```

O `Singleton` estende `Service` com cache: a primeira resolução bem-sucedida cria a instância e as chamadas seguintes retornam o mesmo objeto. Cada instância possui um `RLock` próprio, e todas as leituras passam por ele. A reentrância na mesma thread permite expor valores parciais para quebrar ciclos (`Self()` ou referências circulares entre singletons), enquanto outras threads aguardam a conclusão. Resoluções circulares entre singletons são suportadas apenas na mesma thread. Se a resolução falhar, o cache é limpo e a próxima chamada tentará criar a instância novamente.

A resolução da classe e dos parâmetros usa sempre a `Application` como contexto (`context.get('application')`), não o contexto corrente: um singleton sempre enxerga os recursos do nível da aplicação, mesmo quando resolvido a partir de um contexto aninhado (shadowing em filhos é ignorado). Em árvores de contextos sem `Application`, o contexto corrente é usado.

### ContextSingleton

```python
from logos_cdi.resources import ContextSingleton

# 'session': ContextSingleton('meu_modulo.Session', {'user': Reference('user')})
# app.get('session') is app.get('session')              → True
# app.get('session') is child_context.get('session')     → False (instância por contexto)
```

O `ContextSingleton` estende `Service` com cache **por contexto** (lifetime "scoped"): a instância é criada uma vez por contexto e cacheada em um `WeakKeyDictionary` chaveado pelo contexto da resolução. Diferente do `Singleton`, resolve com o **contexto corrente** (respeitando shadowing em contextos aninhados) e ignora a `Application`. É thread-safe (double-checked locking); para classes com `object.__new__`, suporta `Self()` e ciclos entre context singletons. Se a criação falhar, a entrada do contexto é removida do cache.

## Conceitos

```
Application  (raiz; parent() devolve o contexto interno)
  └── Context  (hierárquico: parent → children)
        └── Container  (mapeia nome → Resource)
              ├── Parameter   → valor literal, resolve referências aninhadas
              ├── Service     → instancia classe/factory com parâmetros injetados (ciclo seguro)
              ├── Singleton   → como Service, mas cacheia a instância (thread-safe, ciclo seguro)
              ├── ContextSingleton → como Service, mas cacheia uma instância POR CONTEXTO (thread-safe, ciclo seguro)
              └── Reference   → ponteiro para outro recurso:
                    ├── Class          → importa classe por path (ex: 'meu_modulo.MinhaClasse')
                    ├── Reference      → resolve outro recurso pelo nome
                    ├── CurrentContext → retorna um decorator fraco do contexto (weak=False retorna o contexto forte)
                    ├── Self           → resolve o recurso atual no contexto
                    ├── Method         → retorna um método/atributo de outro recurso
                    ├── Call           → chama um método de outro recurso com parâmetros resolvidos
                    ├── Decorated      → delega para outro contexto (None se o nome não existir lá)
                    ├── Parent         → delega para o contexto pai (None se não houver pai ou o nome não existir lá)
                    └── Group          → agrupa recursos por regex (com auto referência)
```

### Hierarquia de contextos

Cada `Context` pode ter um `parent` e vários `children`. A resolução (`has`/`get`) sobe na hierarquia:

```python
root = Context(Container({'db.host': Parameter('localhost')}))
child = root.nested(Container({'db.port': Parameter(5432)}))

child.get('db.host')   # 'localhost'  (encontrou no parent)
child.get('db.port')   # 5432         (encontrou no próprio container)
```

### Módulos

`AbstractModule.define_context()` recebe um contexto e retorna um novo (geralmente aninhado, tipicamente via `ContextBuilder(context)...build()`). A `Application` encadeia todos os módulos em sequência — módulos posteriores têm prioridade (shadowing).

## Referência dos componentes

### Resources

| Classe | Descrição |
|---|---|
| `Parameter(value)` | Valor literal. Resolve recursivamente `AbstractReference` e `AbstractResource` aninhados em dicts/listas. |
| `Service(class_or_factory, parameters)` | Instancia uma classe/factory direta, por path string ou `Reference`, com parâmetros resolvidos. Classes com `object.__new__` expõem a instância parcial para ciclos; classes com `__new__` customizado usam a construção normal. Factories comuns retornam o valor diretamente e geradoras são consumidas. |
| `Singleton(class_or_factory, parameters)` | Como `Service`, mas cacheia a instância: `resolve()` retorna sempre o mesmo objeto após uma criação bem-sucedida. `RLock` por instância, inclusive nas leituras; resoluções circulares suportadas apenas na mesma thread. Resolve com a `Application` como contexto. Se a criação falhar, o cache é descartado. |
| `ContextSingleton(class_or_factory, parameters)` | Como `Service`, mas cacheia **uma instância por contexto**: `WeakKeyDictionary` chaveado pelo contexto da resolução. Resolve com o contexto corrente (respeita shadowing; ignora a `Application`). Thread-safe e ciclo-seguro para classes com `object.__new__`. Se a criação falhar, a entrada do contexto é removida. |

### References

| Classe | Descrição |
|---|---|
| `Class('modulo.Classe')` | Importa e retorna a classe dinamicamente. |
| `Reference('nome')` | Resolve outro recurso pelo nome no contexto. |
| `CurrentContext(weak=True)` | Retorna um `ContextDecorator` que delega para o contexto por referência fraca; é o padrão. |
| `CurrentContext(weak=False)` | Retorna o próprio contexto com referência forte. |
| `ContextDecorator(context)` | Implementa `AbstractContext`, delega todas as operações e levanta `ContextExpiredError` após a coleta do contexto. |
| `Self()` | Resolve o recurso atual (`context.get(name)`). |
| `Method('recurso', 'atributo')` | Resolve outro recurso e retorna um método/atributo dele via `getattr`. |
| `Call('recurso', 'metodo', params)` | Chama o método de outro recurso com kwargs resolvidos via `Parameter` (suporta referências aninhadas). |
| `Decorated(ctx)` | Delega a resolução para outro contexto pelo MESMO nome do recurso; retorna `None` se o nome não existir lá. Resolve com o próprio contexto decorado (autocontido): referências internas do recurso decorado enxergam a árvore do contexto decorado, não a do chamador (shadowing do chamador não vaza). |
| `Parent()` | Como o `Decorated`, mas delega para o **contexto pai** do contexto corrente; retorna `None` se não houver pai ou o nome não existir lá. Resolve autocontido na árvore do pai. |
| `Group(pattern, lazy=False, current_only=False)` | Agrupa recursos que casam com o regex. `lazy=True` retorna `Reference`s não resolvidas; `lazy=False` resolve os valores e suporta auto referência circular. `current_only=True` considera apenas os recursos do próprio contexto, sem subir na hierarquia (por padrão o grupo agrega também os dos contextos pais). |

### Utilidades

| Função | Descrição |
|---|---|
| `safe_reference()` | Decorator para métodos geradores. Usa `WeakKeyDictionary` + `ContextVar` para que chamadas recursivas durante a resolução recebam o valor parcial (último `yield`), quebrando ciclos. Resetado após a execução (inclusive em caso de exceção). |

### Builder

| Classe | Descrição |
|---|---|
| `ContextBuilder(parent)` | Interface fluente para construir um contexto aninhado: métodos `add_<recurso>` encadeáveis (`add_parameter`, `add_service`, `add_singleton`, `add_context_singleton`, `add_class`, `add_reference`, `add_method`, `add_call`, `add_decorated`, `add_parent`, `add_group` e o genérico `add(name, resource)`) registram recursos em memória; `build()` dá um `nested` no context pai com um `Container` desses recursos. |

```python
from logos_cdi.builder import ContextBuilder
from logos_cdi.references import Reference

child = ContextBuilder(parent_context) \
    .add_parameter('db.host', 'localhost') \
    .add_service('db', 'meu_modulo.Database', {'host': Reference('db.host')}) \
    .build()

child.get('db.host')  # 'localhost' (e o parent continua visível)
```

### Exceções

| Classe | Quando ocorre |
|---|---|
| `ResourceNotFoundException` | `get()` chamado para um nome inexistente. Tem `.resource_name` e `.container`, este último com o contexto de resolução associado à falha. |
| `ContextExpiredError` | Uma operação é chamada em um `ContextDecorator` cujo contexto já foi coletado. |
| `CDIException` | Classe base das exceções do logos-cdi. |

## Testes

```bash
uv run pytest -v
```

191 testes cobrindo todos os módulos: container, context, application, builder, resources (incl. `Singleton`), references (incl. `Method` e `Call`), util (`safe_reference`), errors e integração.

## Estrutura do projeto

```
src/logos_cdi/
├── __init__.py       # docstring do pacote
├── abstract.py       # ABCs: AbstractContainer, AbstractContext, AbstractResource, AbstractReference
├── container.py      # Container: armazena recursos por nome e resolve
├── context.py        # Context e ContextDecorator: hierarquia, lookup e referência fraca
├── application.py    # Application + AbstractModule: ponto de entrada e módulos
├── resources.py      # Parameter, Service, Singleton, ContextSingleton (com safe_reference)
├── references.py     # Class, Reference, CurrentContext, Self, Method, Call, Decorated, Group
├── util.py           # safe_reference: decorator ciclo-seguro para geradores
├── builder.py        # ContextBuilder: interface fluente add_<recurso> + build() -> parent.nested(Container)
├── error.py          # CDIException, ResourceNotFoundException, ContextExpiredError
└── skills/           # SKILL.md empacotados no wheel (dados do módulo), lidos via importlib.resources
    └── <slug>/SKILL.md
tests/                # 191 testes unitários e de integração
```

## Skills empacotadas no wheel

As skills do projeto ficam em `src/logos_cdi/skills/<slug>/SKILL.md` — dentro do pacote, portanto **incluídas no wheel** como dados do módulo (no desenvolvimento, `.agents/skills/` symlink aponta para o src; consumidores usam `logos collect:skills` para `.agents/skills/`, padrão aberto agentskills.io). Um consumidor do pacote lê os SKILL.md via `importlib.resources`:

```python
from importlib.resources import files

skills_root = files('logos_cdi') / 'skills'
for skill_dir in skills_root.iterdir():
    content = (skill_dir / 'SKILL.md').read_text(encoding='utf-8')
```
