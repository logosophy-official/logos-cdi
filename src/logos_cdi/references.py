from typing import Any, Mapping, Optional
from logos_cdi.abstract import AbstractReference, AbstractContext
from logos_cdi.context import ContextDecorator
from importlib import import_module
from contextvars import ContextVar, copy_context
from re import compile
from weakref import WeakKeyDictionary


class Class(AbstractReference):

    def __init__(self, class_path: str):
        super().__init__()
        self.module_path, self.class_name = class_path.rsplit(".", 1)

    def get(self, context: AbstractContext, name: str) -> Any:
        return getattr(import_module(self.module_path), self.class_name)


class Reference(AbstractReference):

    def __init__(self, resource_name: str):
        super().__init__()
        self.resource_name = resource_name

    def get(self, context: AbstractContext, name: str) -> Any:
        return context.get(self.resource_name, context)


class CurrentContext(AbstractReference):

    def __init__(self, weak: bool = True):
        super().__init__()
        self.weak = weak

    def get(self, context: AbstractContext, name: str) -> Any:
        return ContextDecorator(context) if self.weak else context


class Decorated(AbstractReference):

    def __init__(self, decorated_context: AbstractContext):
        super().__init__()
        self.decorated_context = decorated_context

    def get(self, context: AbstractContext, name: str) -> Any:
        if not self.decorated_context.has(name, self.decorated_context): return None
        return self.decorated_context.get(name, self.decorated_context)


class Parent(AbstractReference):

    def get(self, context: AbstractContext, name: str) -> Any:
        parent = context.parent()
        if parent is None or not parent.has(name, parent): return None
        return parent.get(name, parent)


class Self(AbstractReference):

    def get(self, context: AbstractContext, name: str) -> Any:
        return context.get(name)


class Method(AbstractReference):

    def __init__(self, resource_name: str, method_name: str):
        super().__init__()
        self.resource_name = resource_name
        self.method_name = method_name

    def get(self, context: AbstractContext, name: str) -> Any:
        return getattr(context.get(self.resource_name), self.method_name)


class Call(Method):

    def __init__(self, resource_name: str, method_name: str, parameters: Optional[Mapping[str, Any]]):
        super().__init__(resource_name, method_name)
        self.parameters = {} if parameters is None else parameters
    
    def get(self, context, name):
        method = super().get(context, name)
        from logos_cdi.resources import Parameter
        return method(**Parameter(self.parameters).resolve(context, name))


class Group(AbstractReference):

    def __init__(self, pattern: str, lazy: bool = False, current_only: bool = False):
        super().__init__()
        self.pattern = compile(pattern)
        self.cache = WeakKeyDictionary()
        self.resolution = ContextVar('resolution', default=None)
        self.lazy = lazy
        self.current_only = current_only

    def _get(self, context: AbstractContext, name: str) -> Mapping[str, AbstractReference]:
        if context not in self.cache.keys():
            group = self.cache.setdefault(context, {})
            parent = context.parent()
            if parent is not None and not self.current_only:
                group.update(self._get(parent, name))
            for resource_name in context.resources().keys():
                if match := self.pattern.match(resource_name):
                    group[match.group('name')] = Reference(resource_name)
        return self.cache[context]

    def _resolve(self, group: Mapping[str, AbstractReference], context: AbstractContext, name: str):
        if self.resolution.get() is None:
            resolution = {}
            self.resolution.set(resolution)
            for resource_name, resource_reference in group.items():
                resolution[resource_name] = resource_reference.get(context, name)
        return self.resolution.get()

    def get(self, context: AbstractContext, name: str) -> Any:
        group = self._get(context, name)
        return dict(group) if self.lazy else copy_context().run(self._resolve, group, context, name)
