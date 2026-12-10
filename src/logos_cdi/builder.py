from __future__ import annotations
from typing import Any, Mapping, Optional, Type
from logos_cdi.abstract import AbstractContext, AbstractResource
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.references import Class, Reference, Method, Call, Decorated, Group, Parent
from logos_cdi.resources import Parameter, Service, Singleton, ContextSingleton


class ContextBuilder:

    def __init__(self, parent: AbstractContext):
        super().__init__()
        self._parent = parent
        self._resources: dict[str, AbstractResource] = {}

    def add(self, name: str, resource: AbstractResource) -> 'ContextBuilder':
        self._resources[name] = resource
        return self

    def add_parameter(self, name: str, value: Any) -> 'ContextBuilder':
        return self.add(name, Parameter(value))

    def add_service(self, name: str, class_or_factory: Any, parameters: Optional[Mapping[str, Any]] = None) -> 'ContextBuilder':
        return self.add(name, Service(class_or_factory, parameters or {}))

    def add_singleton(self, name: str, class_or_factory: Any, parameters: Optional[Mapping[str, Any]] = None) -> 'ContextBuilder':
        return self.add(name, Singleton(class_or_factory, parameters or {}))

    def add_context_singleton(self, name: str, class_or_factory: Any, parameters: Optional[Mapping[str, Any]] = None) -> 'ContextBuilder':
        return self.add(name, ContextSingleton(class_or_factory, parameters or {}))

    def add_class(self, name: str, class_path: str) -> 'ContextBuilder':
        return self.add(name, Class(class_path))

    def add_reference(self, name: str, resource_name: str) -> 'ContextBuilder':
        return self.add(name, Reference(resource_name))

    def add_method(self, name: str, resource_name: str, method_name: str) -> 'ContextBuilder':
        return self.add(name, Method(resource_name, method_name))

    def add_call(self, name: str, resource_name: str, method_name: str, parameters: Mapping[str, Any]) -> 'ContextBuilder':
        return self.add(name, Call(resource_name, method_name, parameters))

    def add_decorated(self, name: str, decorated_context: AbstractContext) -> 'ContextBuilder':
        return self.add(name, Decorated(decorated_context))

    def add_parent(self, name: str) -> 'ContextBuilder':
        return self.add(name, Parent())

    def add_group(self, name: str, pattern: str, lazy: bool = False, current_only: bool = False) -> 'ContextBuilder':
        return self.add(name, Group(pattern, lazy, current_only))

    def build(self, type: Optional[Type[AbstractContext]] = None) -> AbstractContext:
        container = Container({resource_name: resource_instance for resource_name, resource_instance in self._resources.items()})
        if type is None:
            return self._parent.nested(container)
        return self._parent.nested(container, type=type)
