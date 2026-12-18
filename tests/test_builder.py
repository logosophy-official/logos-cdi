import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.builder import ContextBuilder
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.error import ResourceNotFoundException
from logos_cdi.references import Group, Reference
from logos_cdi.resources import Parameter, Service, Singleton


class Node:
    def __init__(self, value):
        self.value = value


class Plain:
    pass



class TestContextBuilder:

    def test_build_returns_nested_context(self, context_with_param):
        child = ContextBuilder(context_with_param).build()
        assert child.parent() is context_with_param
        assert isinstance(child, Context)

    def test_build_with_custom_type(self, context_with_param):
        class CustomContext(Context):
            pass
        child = ContextBuilder(context_with_param).build(type=CustomContext)
        assert isinstance(child, CustomContext)

    def test_build_with_custom_type_from_application(self):
        class CustomContext(Context):
            pass
        app = Application(modules=[])
        child = ContextBuilder(app).build(type=CustomContext)
        assert isinstance(child, CustomContext)
        assert child.get('application') is app

    def test_add_parameter(self, context_with_param):
        child = ContextBuilder(context_with_param).add_parameter('child.name', 'test').build()
        assert child.get('child.name') == 'test'

    def test_add_is_fluent(self, context_with_param):
        builder = ContextBuilder(context_with_param)
        assert builder.add('a', Parameter(1)) is builder
        assert builder.add_parameter('b', 2).add_parameter('c', 3) is builder

    def test_child_sees_parent_resources(self, context_with_param):
        child = ContextBuilder(context_with_param).add_parameter('child.key', 'value').build()
        assert child.get('name') == 'test'
        assert child.get('child.key') == 'value'

    def test_shadowing_parent_resource(self, context_with_param):
        child = ContextBuilder(context_with_param).add_parameter('name', 'shadowed').build()
        assert child.get('name') == 'shadowed'

    def test_add_service(self, context_with_param):
        child = ContextBuilder(context_with_param) \
            .add_parameter('node.value', 'v') \
            .add_service('node', 'tests.test_builder.Node', {'value': Reference('node.value')}) \
            .build()
        assert child.get('node').value == 'v'

    def test_add_service_defaults_empty_parameters(self, context_with_param):
        child = ContextBuilder(context_with_param).add_service('plain', 'tests.test_builder.Plain').build()
        assert isinstance(child.get('plain'), Plain)

    def test_add_singleton_caches_instance(self, context_with_param):
        child = ContextBuilder(context_with_param).add_singleton('node', 'tests.test_builder.Node', {'value': 'x'}).build()
        assert child.get('node') is child.get('node')

    def test_add_reference(self, context_with_param):
        child = ContextBuilder(context_with_param).add_reference('alias', 'name').build()
        assert child.get('alias') == 'test'

    def test_add_class(self, context_with_param):
        child = ContextBuilder(context_with_param).add_class('node_class', 'tests.test_builder.Node').build()
        assert child.get('node_class') is Node

    def test_add_method(self, context_with_param):
        child = ContextBuilder(context_with_param) \
            .add_parameter('text', 'hello') \
            .add_method('upper', 'text', 'upper') \
            .build()
        assert child.get('upper')() == 'HELLO'

    def test_add_call(self, context_with_param):
        child = ContextBuilder(context_with_param) \
            .add_parameter('text', 'hello') \
            .add_call('shout', 'text', 'upper', {}) \
            .build()
        assert child.get('shout') == 'HELLO'

    def test_add_decorated(self, empty_context, context_with_param):
        child = ContextBuilder(empty_context) \
            .add_decorated('name', context_with_param) \
            .build()
        assert child.get('name') == 'test'

    def test_add_group(self, context_with_param):
        child = ContextBuilder(context_with_param) \
            .add_parameter('parameter.a', 'a') \
            .add_group('params.group', r'parameter\.(?P<name>.*)') \
            .build()
        assert child.get('params.group') == {'a': 'a'}

    def test_build_multiple_times_creates_siblings(self, context_with_param):
        builder = ContextBuilder(context_with_param).add_parameter('key', 'value')
        child1 = builder.build()
        child2 = builder.build()
        assert child1 is not child2
        assert len(list(context_with_param.children())) == 2

    def test_builder_resources_do_not_touch_parent(self, context_with_param):
        ContextBuilder(context_with_param).add_parameter('temp', 'x').build()
        assert not context_with_param.has('temp')

    def test_missing_resource_raises(self, context_with_param):
        child = ContextBuilder(context_with_param).build()
        with pytest.raises(ResourceNotFoundException):
            child.get('missing')


class BuilderModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return ContextBuilder(context) \
            .add_parameter('parameter.foo', 'foo') \
            .add_reference('parameter.bar', 'parameter.foo') \
            .add_group('parameter.group', r'parameter\.(?P<name>foo|bar)') \
            .build()


class TestBuilderModule:

    def test_module_defines_context_with_builder(self):
        app = Application(modules=[BuilderModule()])
        assert app.get('parameter.foo') == 'foo'
        assert app.get('parameter.bar') == 'foo'
        assert app.get('parameter.group') == {'foo': 'foo', 'bar': 'foo'}

    def test_module_builder_context_is_nested_in_application(self):
        app = Application(modules=[BuilderModule()])
        assert app.get('parameter.foo')
        assert app.get('application') is app

    def test_later_modules_shadow_earlier_ones(self):
        class OverrideModule(AbstractModule):
            def define_context(self, context: AbstractContext) -> AbstractContext:
                return ContextBuilder(context).add_parameter('parameter.foo', 'shadowed').build()

        app = Application(modules=[BuilderModule(), OverrideModule()])
        assert app.get('parameter.foo') == 'shadowed'


class TestBuilderParent:

    def test_add_parent(self, context_with_param):
        child = ContextBuilder(context_with_param).add_parent('name').build()
        assert child.get('name') == 'test'
