---
name: logos-cdi-references
description: Load when wiring dependencies between resources in logos-cdi — Reference (by name), Self, CurrentContext, Class (dotted import), Method (getattr on another resource), Call (invoke a method with resolved parameters) and Group (regex-based grouping of resources).
---

# logos-cdi: References

Referências (`AbstractReference`) implementam `get(context, name)`; `resolve` delega a `get`. Usadas dentro de `Parameter` aninhados ou como recursos no container.

```python
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Class, Reference, CurrentContext, Self, Method, Call, Group
from logos_cdi.resources import Parameter, Service
```

## Reference — ponteiro por nome

```python
Container({
    'parameter.foo': Parameter('foo'),
    'parameter.bar': Reference('parameter.foo'),  # app.get('parameter.bar') == 'foo'
})
```

## Class — importa classe por path dotted

```python
'logger_cls': Class('meu_modulo.MeuLogger')  # faz import_module + getattr
```

## Self — o próprio recurso atual

```python
'node': Service('meu_modulo.Node', {'ref': Self()})
# app.get('node').ref is app.get('node')  -> True (ciclo seguro)
```

## CurrentContext — o próprio contexto

```python
'ctx': CurrentContext()  # resolve para o context em que foi resolvido
```

## Method — método/atributo de outro recurso

```python
'upper': Method('parameter.foo', 'upper')  # getattr(app.get('parameter.foo'), 'upper')
```

O primeiro argumento também aceita uma **referência** (`Reference`, `Decorated`, etc.) no lugar do nome — útil para decorar: com `Decorated(inner)`, o mesmo nome é procurado no contexto decorado:

```python
inner = Context(Container({'greeter': Parameter(Greeter())}))
Container({
    'greeter': Method(Decorated(inner), 'greet'),  # método do 'greeter' de inner
})
```

## Call — chama um método de outro recurso com parâmetros

`Call` estende `Method`: em vez de retornar o método, **chama-o** com kwargs. Os parâmetros são resolvidos via `Parameter`, portanto suportam referências aninhadas:

```python
Container({
    'greeter': Parameter(Greeter()),
    'parameter.name': Parameter('world'),
    'greeting': Call('greeter', 'greet', {'name': Reference('parameter.name')}),
})
app.get('greeting')  # 'hello world!'  — method(**Parameter(params).resolve(context, name))
```

Como `Method`, o alvo do `Call` pode ser uma referência. Com `Decorated(inner, 'greeter')` (nome explícito), fica claro de qual recurso do contexto decorado vem o método:

```python
Container({
    'greeting': Call(Decorated(inner, 'greeter'), 'greet', {'name': 'logos'}),
})
# chama inner.get('greeter').greet(name='logos')
```

## Group — agrupa recursos por regex (com grupo nomeado `name`)

```python
Container({
    'parameter.foo': Parameter('foo'),
    'parameter.bar': Parameter('foo'),
    'parameter.group': Group(r'parameter\.(?P<name>.*)'),
})
app.get('parameter.group')
# {'foo': 'foo', 'bar': 'foo', 'group': {...}} — o próprio grupo entra (auto referência)
```

- O padrão precisa do grupo nomeado `(?P<name>...)`; cada recurso que casa vira uma entrada no dict.
- `Group` percorre os recursos do contexto **e dos parents**.
- `lazy=True` retorna o dict de `Reference`s sem resolver; `lazy=False` (padrão) resolve os valores e suporta auto referência circular (`group['group'] is group`).
- Cache por contexto via `WeakKeyDictionary`; a resolução usa `ContextVar` + `copy_context()`.

## Padrões com alvo por referência (Method/Call)

Como o primeiro argumento de `Method`/`Call` aceita qualquer `AbstractReference`, dá para:

```python
# decorar via outro contexto, com nome explícito
'greeting': Call(Decorated(inner, 'greeter'), 'greet', {'name': 'logos'})

# chamar método direto numa classe importada (sem registrar recurso intermediário)
'wrapped': Call(Class('meu_modulo.Decorator'), 'wrap', {'target': Reference('greeter.base')})

# alvo dinâmico: método do próprio contexto de execução
'lookup': Method(CurrentContext(), 'get')
```

- Os parâmetros do `Call` também resolvem referências aninhadas — dá para injetar `Reference`, `Decorated` etc. dentro dos próprios kwargs.
- `Decorated` sem `resource_name` usa o mesmo nome do recurso que invoca; com `resource_name` explícito, o alvo fica visível no código.
