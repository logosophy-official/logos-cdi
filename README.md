# logos-cdi

Biblioteca de **Injeção de Dependência com Contextos Hierárquicos** (CDI — Contexts and Dependency Injection) para Python 3.14+.

Permite organizar recursos (parâmetros, serviços, referências) em contextos aninhados, com resolução preguiçosa e suporte a auto referência circular.

## Instalação

```bash
uv add logos-cdi
# ou
pip install logos-cdi
```

Requer Python >= 3.14. Sem dependências externas.

## Exemplo rápido

```python
from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
from logos_cdi.references import Reference, Group
from logos_cdi.resources import Parameter


class SampleModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return context.nested(Container({
            'parameter.foo': Parameter('foo'),
            'parameter.bar': Reference('parameter.foo'),       # aponta para parameter.foo
            'parameter.group': Group(r'parameter\.(?P<name>.*)'),  # agrupa por regex
        }))


app = Application(modules=[SampleModule()])

print(app.get('parameter.foo'))    # 'foo'
print(app.get('parameter.bar'))    # 'foo' (resolvido via referência)
print(app.get('parameter.group'))  # {'foo': 'foo', 'bar': 'foo', 'group': {...}}
```

O `parameter.group` inclui **auto referência circular**: `group['group'] is group`.

## Conceitos

```
Application  (raiz, sem parent)
  └── Context  (hierárquico: parent → children)
        └── Container  (mapeia nome → Resource)
              ├── Parameter   → valor literal, resolve referências aninhadas
              ├── Service     → instancia classe com parâmetros injetados
              └── Reference   → ponteiro para outro recurso:
                    ├── Class          → importa classe por path (ex: 'meu_modulo.MinhaClasse')
                    ├── Reference      → resolve outro recurso pelo nome
                    ├── CurrentContext → retorna o próprio contexto
                    ├── Self           → resolve o recurso atual no contexto
                    ├── Decorated      → delega para outro contexto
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

`AbstractModule.define_context()` recebe um contexto e retorna um novo (geralmente aninhado). A `Application` encadeia todos os módulos em sequência — módulos posteriores têm prioridade (shadowing).

## Referência dos componentes

### Resources

| Classe | Descrição |
|---|---|
| `Parameter(value)` | Valor literal. Resolve recursivamente `AbstractReference` e `AbstractResource` aninhados em dicts/listas. |
| `Service(class_or_factory, parameters)` | Instancia uma classe (por path string ou `Reference`) com kwargs injetados. |

### References

| Classe | Descrição |
|---|---|
| `Class('modulo.Classe')` | Importa e retorna a classe dinamicamente. |
| `Reference('nome')` | Resolve outro recurso pelo nome no contexto. |
| `CurrentContext()` | Retorna o próprio contexto. |
| `Self()` | Resolve o recurso atual (`context.get(name)`). |
| `Decorated(ctx)` | Delega a resolução para outro contexto. |
| `Group(pattern, lazy=False)` | Agrupa recursos que casam com o regex. `lazy=True` retorna `Reference`s não resolvidas; `lazy=False` resolve os valores e suporta auto referência circular. |

### Exceções

| Classe | Quando ocorre |
|---|---|
| `ResourceNotFoundException` | `get()` chamado para um nome inexistente. Tem `.resource_name` e `.container`. |
| `CDIException` | Classe base das exceções do logos-cdi. |

## Testes

```bash
uv run pytest -v
```

79 testes cobrindo todos os módulos: container, context, application, resources, references, errors e integração.

## Estrutura do projeto

```
src/logos_cdi/
├── abstract.py       # ABCs: AbstractContainer, AbstractContext, AbstractResource, AbstractReference
├── container.py      # Container: armazena recursos por nome e resolve
├── context.py        # Context: hierarquia parent/children com lookup recursivo
├── application.py    # Application + AbstractModule: ponto de entrada e módulos
├── resources.py      # Parameter, Service
├── references.py     # Class, Reference, CurrentContext, Self, Decorated, Group
└── error.py          # CDIException, ResourceNotFoundException
tests/                # 79 testes unitários e de integração
```
