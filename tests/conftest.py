import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Reference, Group
from logos_cdi.resources import Parameter


class SampleModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return context.nested(Container({
            'parameter.foo': Parameter('foo'),
            'parameter.bar': Reference('parameter.foo'),
            'parameter.group': Group(r'parameter\.(?P<name>.*)'),
        }))


@pytest.fixture
def app() -> Application:
    return Application(modules=[SampleModule()])


@pytest.fixture
def empty_context() -> Context:
    return Context(Container({}))


@pytest.fixture
def context_with_param() -> Context:
    return Context(Container({
        'name': Parameter('test'),
    }))
