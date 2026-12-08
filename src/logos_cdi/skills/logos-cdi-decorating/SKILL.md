---
name: logos-cdi-decorating
description: Load when decorating, overriding or extending resources/contexts in logos-cdi — the Decorated reference (delegate resolution to another context), module shadowing (later modules win) and child contexts overriding parents.
---

# logos-cdi: Decorar recursos e contextos

## Decorated — delegar resolução para outro contexto

`Decorated(decorated_context)` resolve o recurso chamando `decorated_context.get(name, context)` — ou seja, "decora" outro contexto, podendo adicionar/sobrescrever recursos em volta dele:

```python
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Decorated
from logos_cdi.resources import Parameter

base = Context(Container({
    'greeting': Parameter('hello'),
    'name': Parameter('world'),
}))

# contexto decorado: herda 'greeting' de base e sobrescreve 'name'
decorated = Context(Container({
    'name': Parameter('logos'),
    'message': Decorated(base),  # qualquer nome cai no base; 'greeting' vem de lá
}))

decorated.get('greeting')  # 'hello'  (veio do contexto decorado)
decorated.get('name')      # 'logos'  (overrides local)
```

Uso típico: embrulhar um contexto existente para adicionar recursos sem modificá-lo.

- O segundo argumento opcional `resource_name` fixa qual recurso será lido do contexto decorado (por padrão, o mesmo nome do recurso que invoca o `Decorated`):

```python
ctx = Context(Container({'ref': Decorated(base, 'greeting')}))
ctx.get('ref')  # base.get('greeting') — nome explícito, independente de 'ref'
```

- Se o nome **não existir** no contexto decorado (`decorated_context.has(name, context)` falso), `Decorated` retorna `None` em vez de levantar `ResourceNotFoundException`:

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
