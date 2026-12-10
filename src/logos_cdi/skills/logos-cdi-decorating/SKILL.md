---
name: logos-cdi-decorating
description: Load when decorating, overriding or extending resources/contexts in logos-cdi — the Decorated reference (delegate resolution to another context), module shadowing (later modules win) and child contexts overriding parents.
---

# logos-cdi: Decorar recursos e contextos

## Decorated — delegar resolução para outro contexto

`Decorated(decorated_context)` resolve o recurso chamando `decorated_context.get(name, decorated_context)` — delegação **pelo mesmo nome** para outro contexto (autocontido: resolve com o próprio contexto decorado, não com o contexto do chamador):

```python
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Decorated
from logos_cdi.resources import Parameter

base = Context(Container({
    'greeting': Parameter('hello'),
    'name': Parameter('world'),
}))

# contexto decorado: 'greeting' vem de base (mesmo nome); 'name' é override local
decorated = Context(Container({
    'name': Parameter('logos'),
    'greeting': Decorated(base),  # delega 'greeting' para base
}))

decorated.get('greeting')  # 'hello'  (veio do contexto decorado)
decorated.get('name')      # 'logos'  (override local)
```

Uso típico: embrulhar um contexto existente para adicionar/sobrescrever recursos por nome sem modificá-lo.

- Se o nome **não existir** no contexto decorado (`decorated_context.has(name, decorated_context)` falso), `Decorated` retorna `None` em vez de levantar `ResourceNotFoundException`:

- **Autocontido**: referências internas do recurso decorado (ex: `Reference('db.dsn')` dentro de um `Service` do contexto decorado) resolvem na árvore **do contexto decorado** — shadowing do chamador não vaza para dentro.

```python
base = Context(Container({}))  # vazio
ctx = Context(Container({'missing': Decorated(base)}))
ctx.get('missing')  # None
```

## Shadowing por módulos

Na `Application`, módulos são aplicados em sequência e **os últimos têm prioridade**:

```python
class BaseModule(AbstractModule):
    def define_context(self, context):
        return context.nested(Container({'feature.x': Parameter('base')}))

class OverrideModule(AbstractModule):
    def define_context(self, context):
        return context.nested(Container({'feature.x': Parameter('override')}))

app = Application(modules=[BaseModule(), OverrideModule()])
app.get('feature.x')  # 'override'
```

## Filho sobrescreve pai

Como `Context.get` tenta o próprio container antes de subir ao parent, um recurso no filho sempre sombreia o mesmo nome no pai:

```python
root = Context(Container({'db.host': Parameter('localhost')}))
child = root.nested(Container({'db.host': Parameter('child-host')}))
child.get('db.host')  # 'child-host'
root.get('db.host')   # 'localhost'
```
