"""Integration tests based on src/main.py example."""

import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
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
def app():
    return Application(modules=[SampleModule()])


class TestSampleModule:

    def test_parameter_foo(self, app):
        assert app.get('parameter.foo') == 'foo'

    def test_parameter_bar_references_foo(self, app):
        assert app.get('parameter.bar') == 'foo'

    def test_parameter_group(self, app):
        group = app.get('parameter.group')
        assert group['foo'] == 'foo'
        assert group['bar'] == 'foo'

    def test_parameter_group_self_reference(self, app):
        group = app.get('parameter.group')
        assert group['group'] is group

    def test_has_resources(self, app):
        assert app.has('parameter.foo') is True
        assert app.has('parameter.bar') is True
        assert app.has('parameter.group') is True
        assert app.has('parameter.missing') is False
