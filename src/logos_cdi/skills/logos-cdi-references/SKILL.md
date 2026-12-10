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
- `Group` percorre os recursos do contexto **e dos parents**; `current_only=True` considera **apenas o próprio contexto**, sem subir na hierarquia.
- `lazy=True` retorna o dict de `Reference`s sem resolver; `lazy=False` (padrão) resolve os valores e suporta auto referência circular (`group['group'] is group`).
- Cache por contexto via `WeakKeyDictionary`; a resolução usa `ContextVar` + `copy_context()`.
