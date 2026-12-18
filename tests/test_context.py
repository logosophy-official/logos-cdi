import gc
import weakref

import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.container import Container
from logos_cdi.context import Context, ContextDecorator
from logos_cdi.error import ContextExpiredError, ResourceNotFoundException
from logos_cdi.references import CurrentContext
from logos_cdi.resources import Parameter


class TestContextHierarchy:

    def test_parent_is_none_by_default(self, empty_context):
        assert empty_context.parent() is None

    def test_nested_creates_child_with_parent(self, context_with_param):
        child = context_with_param.nested(Container({'child_key': Parameter('child_val')}))
        assert child.parent() is context_with_param

    def test_children_returns_nested_contexts(self, context_with_param):
        child1 = context_with_param.nested(Container({}))
        child2 = context_with_param.nested(Container({}))
        children = list(context_with_param.children())
        assert len(children) == 2
        assert child1 in children
        assert child2 in children

    def test_nested_with_custom_type(self, context_with_param):
        class CustomContext(Context):
            pass
        child = context_with_param.nested(Container({}), type=CustomContext)
        assert isinstance(child, CustomContext)
        assert child.parent() is context_with_param

    def test_nested_default_type_is_same_class(self, context_with_param):
        child = context_with_param.nested(Container({}))
        assert type(child) is type(context_with_param)


class TestContextHas:

    def test_has_in_own_container(self, context_with_param):
        assert context_with_param.has('name') is True

    def test_has_not_in_own_container(self, context_with_param):
        assert context_with_param.has('missing') is False

    def test_has_in_parent(self, context_with_param):
        child = context_with_param.nested(Container({}))
        assert child.has('name') is True

    def test_has_in_parent_preserves_resolution_context(self):
        class RecordingContainer(Container):
            def __init__(self, resources):
                super().__init__(resources)
                self.contexts = []

            def has(self, name, context):
                self.contexts.append(context)
                return super().has(name, context)

        parent_container = RecordingContainer({'name': Parameter('test')})
        parent = Context(parent_container)
        child = parent.nested(Container({}))

        assert child.has('name') is True
        assert parent_container.contexts[-1] is child

    def test_has_not_in_parent_or_self(self, context_with_param):
        child = context_with_param.nested(Container({}))
        assert child.has('nonexistent') is False

    def test_has_with_explicit_context(self, context_with_param):
        other = Context(Container({}))
        assert context_with_param.has('name', other) is True


class TestContextGet:

    def test_get_from_own_container(self, context_with_param):
        assert context_with_param.get('name') == 'test'

    def test_get_from_parent(self, context_with_param):
        child = context_with_param.nested(Container({'child': Parameter('child_val')}))
        assert child.get('name') == 'test'

    def test_get_prefers_own_over_parent(self, context_with_param):
        child = context_with_param.nested(Container({'name': Parameter('child_name')}))
        assert child.get('name') == 'child_name'

    def test_get_missing_raises(self, empty_context):
        with pytest.raises(ResourceNotFoundException) as exc_info:
            empty_context.get('nope')
        assert exc_info.value.resource_name == 'nope'
        assert exc_info.value.container is empty_context

    def test_get_deep_hierarchy(self):
        root = Context(Container({'root_key': Parameter('root_val')}))
        mid = root.nested(Container({'mid_key': Parameter('mid_val')}))
        leaf = mid.nested(Container({'leaf_key': Parameter('leaf_val')}))
        assert leaf.get('root_key') == 'root_val'
        assert leaf.get('mid_key') == 'mid_val'
        assert leaf.get('leaf_key') == 'leaf_val'


class TestContextResources:

    def test_resources_returns_own(self, context_with_param):
        resources = context_with_param.resources()
        assert 'name' in resources

    def test_resources_with_explicit_context(self, context_with_param):
        other = Context(Container({}))
        resources = context_with_param.resources(other)
        assert 'name' in resources


class TestContextDecorator:

    def test_implements_context_contract(self):
        decorator = ContextDecorator(Context(Container({})))
        assert isinstance(decorator, AbstractContext)

    def test_delegates_lookup_and_resources(self):
        context = Context(Container({'name': Parameter('value')}))
        decorator = ContextDecorator(context)
        assert decorator.has('name') is True
        assert decorator.get('name') == 'value'
        assert decorator.resources() == context.resources()

    def test_delegates_hierarchy(self):
        parent = Context(Container({}))
        context = parent.nested(Container({}))
        child = context.nested(Container({}))
        decorator = ContextDecorator(context)
        assert decorator.parent() is parent
        assert list(decorator.children()) == [child]
        nested = decorator.nested(Container({}))
        assert nested.parent() is context

    def test_preserves_explicit_resolution_context(self):
        context = Context(Container({'ctx': CurrentContext(weak=False)}))
        other = Context(Container({}))
        decorator = ContextDecorator(context)
        assert decorator.get('ctx', other) is other

    def test_does_not_keep_context_alive(self):
        context = Context(Container({}))
        context_ref = weakref.ref(context)
        decorator = ContextDecorator(context)
        del context
        gc.collect()
        assert context_ref() is None
        with pytest.raises(ContextExpiredError, match='Context has expired'):
            decorator.get('name')
