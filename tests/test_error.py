import pytest

from logos_cdi.container import Container
from logos_cdi.error import CDIException, ResourceNotFoundException


class TestCDIException:

    def test_message(self):
        container = Container({})
        exc = CDIException('something went wrong', container)
        assert str(exc) == 'something went wrong'
        assert exc.container is container

    def test_is_exception(self):
        container = Container({})
        exc = CDIException('msg', container)
        assert isinstance(exc, Exception)


class TestResourceNotFoundException:

    def test_message_includes_resource_name(self):
        container = Container({})
        exc = ResourceNotFoundException('my_resource', container)
        assert 'my_resource' in str(exc)
        assert 'not found' in str(exc)

    def test_resource_name_attribute(self):
        container = Container({})
        exc = ResourceNotFoundException('foo', container)
        assert exc.resource_name == 'foo'

    def test_container_attribute(self):
        container = Container({})
        exc = ResourceNotFoundException('foo', container)
        assert exc.container is container

    def test_is_cdi_exception(self):
        container = Container({})
        exc = ResourceNotFoundException('foo', container)
        assert isinstance(exc, CDIException)
