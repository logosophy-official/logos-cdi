---
name: logos-cdi-circular-references
description: Load when handling circular or self references in logos-cdi — safe_reference() on generator methods, Self() in Service parameters, partial instances exposed before __init__ runs, and Group auto-reference.
---

# logos-cdi: Referências circulares

## O problema

`Service` injeta parâmetros no `__init__`. Se um serviço depende de si mesmo (direta ou indiretamente), a resolução entraria em loop. O logos-cdi quebra o ciclo expondo a instância **parcial** antes do `__init__`.

## Como funciona

`Service.resolve` é um generator decorado com `@safe_reference()`:

```python
@safe_reference()
def resolve(self, context, name='anonymous'):
    factory = (
        self._class_or_factory.get(context, name)
        if isinstance(self._class_or_factory, AbstractReference)
        else self._class_or_factory
    )
    if isinstance(factory, type):
        if factory.__new__ is object.__new__:
            instance = object.__new__(factory)
            yield instance
            parameters = Parameter(self._parameters).resolve(context, name)
            instance.__init__(**parameters)
        else:
            parameters = Parameter(self._parameters).resolve(context, name)
            yield factory(**parameters)
    else:
        result = factory(lambda: Parameter(self._parameters).resolve(context, name))
        if isinstance(result, GeneratorType):
            yield from result
        else:
            yield result
```

`safe_reference()` (em `logos_cdi/util.py`) usa `WeakKeyDictionary` + `ContextVar`: cada `yield` registra o valor; uma chamada recursiva durante a resolução recebe esse valor parcial; ao sair, o `ContextVar` é resetado (inclusive em exceção). O retorno final é o **último** `yield`.

## Exemplo: serviço com auto referência

```python
from logos_cdi.references import Self
from logos_cdi.resources import Service

class Node:
    def __init__(self, ref):
        self.ref = ref

Container({
    'node': Service('meu_modulo.Node', {'ref': Self()}),
})
# app.get('node').ref is app.get('node')  ->  True
```

## Ciclo entre dois serviços

```python
Container({
    'a': Service('mod.A', {'b': Reference('b')}),
    'b': Service('mod.B', {'a': Reference('a')}),
})
# a recebe b parcial (sem __init__ ainda) e vice-versa — sem loop infinito
```

## Group também tem auto referência

`Group(r'parameter\.(?P<name>.*)')` inclui o próprio grupo no resultado (`group['group'] is group`), resolvido via `ContextVar` de resolução.

## Regra prática

- Use `Self()` quando um serviço precisa de si mesmo.
- Use `Reference('outro')` para ciclos entre serviços — o `safe_reference` entrega a instância parcial.
- A instância parcial está disponível para classes que usam `object.__new__`; classes com `__new__` customizado usam construção normal e não expõem uma parcial.
- Factories geradoras devem fazer `yield` do valor parcial antes de resolver dependências circulares.
- Se um recurso custom seu for generator e puder ser reentrante, decore com `@safe_reference()`.
