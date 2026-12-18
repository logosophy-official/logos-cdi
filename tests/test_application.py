from pathlib import Path

import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
from logos_cdi.context import ContextDecorator
from logos_cdi.error import ResourceNotFoundException
from logos_cdi.resources import Parameter


class EmptyModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return context


class TestApplicationInit:

    def test_application_is_context(self, app):
        assert isinstance(app, AbstractContext)

    def test_application_has_itself_as_resource(self, app):
        assert app.has('application') is True
        assert app.get('application') is app

    def test_context_resource_returns_current_context(self, app):
        assert app.has('context') is True
        context = app.get('context')
        assert isinstance(context, AbstractContext)
        assert context.get('application') is app

    def test_context_resource_resolves_given_context(self, app):
        child = app.nested(Container({}))
        context = child.get('context', child)
        assert isinstance(context, ContextDecorator)
        assert context.get('application') is app

    def test_parent_returns_internal_context(self, app):
        internal = app.parent()
        assert internal is not None
        assert internal.get('application') is app

    def test_empty_modules(self):
        app = Application(modules=[])
        assert app.has('application') is True
        assert app.has('anything') is False


class TestApplicationModules:

    def test_module_resources_available(self, app):
        assert app.has('parameter.foo') is True
        assert app.get('parameter.foo') == 'foo'

    def test_multiple_modules(self):
        class ModuleA(AbstractModule):
            def define_context(self, context):
                return context.nested(Container({'a': Parameter('A')}))

        class ModuleB(AbstractModule):
            def define_context(self, context):
                return context.nested(Container({'b': Parameter('B')}))

        app = Application(modules=[ModuleA(), ModuleB()])
        assert app.get('a') == 'A'
        assert app.get('b') == 'B'

    def test_module_chain_order(self):
        class ModuleA(AbstractModule):
            def define_context(self, context):
                return context.nested(Container({'key': Parameter('from_A')}))

        class ModuleB(AbstractModule):
            def define_context(self, context):
                return context.nested(Container({'key': Parameter('from_B')}))

        app = Application(modules=[ModuleA(), ModuleB()])
        # ModuleB is nested deeper, so it shadows ModuleA
        assert app.get('key') == 'from_B'

    def test_missing_resource_raises(self, app):
        with pytest.raises(ResourceNotFoundException):
            app.get('nonexistent')


class TestApplicationNested:

    def test_nested_creates_child(self, app):
        child = app.nested(Container({'child_key': Parameter('child_val')}))
        assert child.parent() is not None
        assert child.get('child_key') == 'child_val'

    def test_nested_can_access_parent_resources(self, app):
        child = app.nested(Container({}))
        assert child.get('parameter.foo') == 'foo'

    def test_children(self, app):
        child = app.nested(Container({}))
        assert child in list(app.children())


class TestDirname:

    def test_module_dirname_is_module_directory(self):
        module = EmptyModule()
        assert module.dirname == Path(__file__).parent

    def test_inline_module_dirname_is_test_file_directory(self):
        class InlineModule(AbstractModule):
            def define_context(self, context):
                return context

        module = InlineModule()
        assert module.dirname == Path(__file__).parent

    def test_application_dirname_is_caller_file(self):
        app = Application(modules=[])
        assert app.dirname == Path(__file__)


class TestApplicationParent:

    def test_parent_chain_reaches_root_context(self, app):
        """app.parent() devolve o contexto interno; subindo a cadeia chega-se à raiz (parent None)."""
        current = app.parent()
        while current.parent() is not None:
            current = current.parent()
        assert current.get('application') is app
        context = current.get('context')
        assert isinstance(context, ContextDecorator)
        assert context.get('application') is app

    def test_bare_context_parent_is_none(self, empty_context):
        assert empty_context.parent() is None
