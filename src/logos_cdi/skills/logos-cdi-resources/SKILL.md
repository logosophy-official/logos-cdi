---
name: logos-cdi-resources
description: Load when defining resources in a logos-cdi container — Parameter for literal values (including nested dicts/lists containing references) and Service for instantiating classes by dotted path or factories with injected parameters.
---

# logos-cdi: Resources (Parameter e Service)

Recursos são registrados num `Container` como `{'nome': Recurso(...)}` e resolvidos com `resolve(context, name)`.

## Parameter — valor literal

```python
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Reference
from logos_cdi.resources import Parameter

ctx = Context(Container({
    'foo': Parameter('bar'),
    'config': Parameter({'host': 'localhost', 'tags': ['a', 'b']}),
    'alias': Parameter({'key': Reference('foo')}),  # resolve referências dentro de dict/list
}))

ctx.get('foo')     # 'bar'
ctx.get('config')  # {'host': 'localhost', 'tags': ['a', 'b']}
ctx.get('alias')   # {'key': 'bar'}
```

- `Parameter.resolve` percorre recursivamente dicts e listas; qualquer `AbstractReference` ou `AbstractResource` aninhado é resolvido no contexto.

## Service — instancia classe ou factory

```python
from logos_cdi.resources import Service
from logos_cdi.references import Reference, Self

Container({
    # classe por path dotted (vira referência Class internamente):
    'node': Service('meu_modulo.Node', {'ref': Self()}),
    # ou factory (callable) — recebe uma callable lazy dos parâmetros:
    'conn': Service(lambda params: make_conn(**params()), {'host': 'db.host'}),
})
```

- Se `class_or_factory` resolve para uma **classe** (`isinstance(factory, type)`): a instância é criada com `object.__new__`, exposta via `yield` **antes** de `__init__`, e só então os parâmetros são injetados com `instance.__init__(**parameters)`. Isso permite ciclos (ver skill `logos-cdi-circular-references`).
- Se resolve para outra coisa (factory): vale `yield from factory(lambda: Parameter(self._parameters).resolve(context, name))` — a factory recebe uma thunk lazy que resolve os parâmetros na hora certa.
- `class_or_factory` pode ser string de path (`'modulo.Classe'`) ou uma `AbstractReference` (ex: `Class('modulo.Classe')`).
- `parameters` é um mapping nome -> valor; valores podem ser `Parameter`, `Reference`, etc. (resolvidos via `Parameter` internamente).

## Singleton e ContextSingleton — cache de instâncias

```python
from logos_cdi.resources import Singleton, ContextSingleton

Container({
    # Singleton: uma instância por Application; resolve no nível da aplicação
    'db': Singleton('meu_modulo.Database', {'dsn': Reference('db.dsn')}),
    # ContextSingleton: uma instância POR CONTEXTO; resolve com o contexto corrente
    'session': ContextSingleton('meu_modulo.Session', {'user': Reference('user')}),
})
```

- `Singleton` cacheia `self.instance` e resolve com a `Application` como contexto (`context.get('application')` se existir) — shadowing em contextos filhos é ignorado. Thread-safe (double-checked locking com `threading.Lock`).
- `ContextSingleton` cacheia em `WeakKeyDictionary` chaveado pelo contexto da resolução — cada contexto recebe a própria instância, respeitando shadowing (diferente do `Singleton`). Thread-safe e ciclo-seguro (instância parcial exposta via `safe_reference`, suporta `Self()`).
- Ambos estendem `Service`: `class_or_factory` e `parameters` seguem a mesma semântica do `Service`.
- No `ContextBuilder`: `add_singleton(...)` e `add_context_singleton(...)`.
