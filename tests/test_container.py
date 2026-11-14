import pytest

from logos_cdi.abstract import AbstractResource, AbstractContext
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.error import ResourceNotFoundException
from logos_cdi.resources import Parameter


class TestContainerHas:

    def test_has_existing_resource(self):
        container = Container({'foo': Parameter('bar')})
        context = Context(container)
        assert container.has('foo', context) is True

    def test_has_missing_resource(self):
        container = Container({'foo': Parameter('bar')})
        context = Context(container)
        assert container.has('baz', context) is False

    def test_has_empty_container(self):
        container = Container({})
        context = Context(container)
        assert container.has('anything', context) is False


class TestContainerGet:

    def test_get_existing_resource(self):
        container = Container({'foo': Parameter('bar')})
        context = Context(container)
        assert container.get('foo', context) == 'bar'

    def test_get_missing_resource_raises(self):
        container = Container({})
        context = Context(container)
        with pytest.raises(ResourceNotFoundException) as exc_info:
            container.get('missing', context)
        assert exc_info.value.resource_name == 'missing'
        assert 'missing' in str(exc_info.value)

    def test_get_resolves_resource_with_context(self):
        container = Container({'name': Parameter('value')})
        context = Context(container)
        result = container.get('name', context)
        assert result == 'value'


class TestContainerResources:

    def test_resources_returns_all(self):
        resources = {
            'a': Parameter(1),
            'b': Parameter(2),
        }
        container = Container(resources)
        context = Context(container)
        result = container.resources(context)
        assert set(result.keys()) == {'a', 'b'}
        assert result['a'] is resources['a']
        assert result['b'] is resources['b']

    def test_resources_empty(self):
        container = Container({})
        context = Context(container)
        assert container.resources(context) == {}

    def test_resources_returns_copy(self):
        resources = {'a': Parameter(1)}
        container = Container(resources)
        context = Context(container)
        result = container.resources(context)
        result['c'] = Parameter(3)
        assert 'c' not in container.resources(context)
