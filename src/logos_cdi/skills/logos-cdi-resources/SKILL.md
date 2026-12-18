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
    # ou factory direta — recebe uma callable lazy dos parâmetros:
    'conn': Service(lambda params: make_conn(**params()), {'host': Reference('db.host')}),
})
```

- Se `class_or_factory` resolve para uma **classe** que usa `object.__new__`: a instância é criada com `object.__new__`, exposta via `yield` **antes** de `__init__`, e só então os parâmetros são injetados. Isso permite ciclos (ver skill `logos-cdi-circular-references`).
- Classes com `__new__` customizado, incluindo vários built-ins, usam a construção normal `factory(**parameters)`. `__new__` e `__init__` preservam sua semântica, mas não há instância parcial para referências circulares.
- Factories recebem uma thunk lazy. Factories comuns retornam o resultado diretamente; factories geradoras são consumidas e o último `yield` é retornado.
- Um resultado final `None` é inválido e levanta `ValueError`.
- `class_or_factory` pode ser uma classe/factory direta, string de path (`'modulo.Classe'`) ou uma `AbstractReference` (ex: `Class('modulo.Classe')`).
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

- `Singleton` cacheia `self.instance` e resolve com a `Application` como contexto (`context.get('application')` se existir) — shadowing em contextos filhos é ignorado. Cada instância tem seu próprio `RLock`, usado inclusive nas leituras; a reentrância na mesma thread expõe parciais para ciclos, enquanto outras threads aguardam a conclusão. Resoluções circulares entre singletons são suportadas apenas na mesma thread. Se a criação falhar, a instância parcial é descartada.
- `ContextSingleton` cacheia em `WeakKeyDictionary` chaveado pelo contexto da resolução — cada contexto recebe a própria instância, respeitando shadowing (diferente do `Singleton`). Thread-safe e ciclo-seguro para classes com `object.__new__`. Se a criação falhar, a entrada do contexto é removida. Ao injetar `CurrentContext()` (fraco por padrão), a instância recebe um `ContextDecorator`, evitando que essa injeção, isoladamente, retenha o contexto usado como chave; `CurrentContext(weak=False)` mantém a referência forte.
- Ambos estendem `Service`: `class_or_factory` e `parameters` seguem a mesma semântica do `Service`.
- No `ContextBuilder`: `add_singleton(...)` e `add_context_singleton(...)`.
