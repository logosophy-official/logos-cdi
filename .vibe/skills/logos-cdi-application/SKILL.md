---
name: logos-cdi-application
description: Load when creating or configuring a logos-cdi Application — modules via AbstractModule.define_context, the context hierarchy (nested/parent/children), and app.get/app.has lookups that walk up parents.
---

# logos-cdi: Application e hierarquia de contextos

## Criar uma Application com módulos

`Application` é o ponto de entrada. Recebe uma lista de módulos; cada módulo recebe o contexto atual e retorna um novo (geralmente aninhado):

```python
from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
from logos_cdi.resources import Parameter

class SampleModule(AbstractModule):
    def define_context(self, context: AbstractContext) -> AbstractContext:
        return context.nested(Container({
            'parameter.foo': Parameter('foo'),
        }))

app = Application(modules=[SampleModule()])
print(app.get('parameter.foo'))  # 'foo'
```

- `Application(modules=[...])` cria internamente um `Context(Container({'application': Parameter(self)}))` — ou seja, **sempre existe o recurso `'application'`** apontando para a própria Application.
- Depois aplica `define_context` de cada módulo em sequência. **Módulos posteriores têm prioridade (shadowing)**: se dois definem o mesmo nome, vale o do último.

## Hierarquia de contextos

```python
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.resources import Parameter

root = Context(Container({'db.host': Parameter('localhost')}))
child = root.nested(Container({'db.port': Parameter(5432)}))

child.get('db.host')   # 'localhost' — achou no parent
child.get('db.port')   # 5432 — achou no próprio container
root.parent()          # None
child.parent() is root # True
list(child.children()) # []
```

- `context.nested(container, type=None)` cria um filho (por padrão do mesmo tipo do contexto; `type` permite subclass).
- `has`/`get` sobem na hierarquia: o filho vê os recursos do pai, mas o pai não vê os do filho.
- `Application.nested(container)` delega para o contexto interno: `app.nested(Container({...}))`.
- `children` usa `WeakSet` — filhos são mantidos fracamente.

## Lookup

```python
app.has('parameter.foo')  # True
app.get('parameter.foo')  # 'foo'
app.get('inexistente')    # levanta ResourceNotFoundException (ver skill logos-cdi-patterns)
```

`has`/`get` aceitam `context` opcional: `app.get('x', context=algum_context)`.
