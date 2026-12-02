from typing import Any, Mapping, Optional, Union
from logos_cdi.abstract import AbstractReference, AbstractContext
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

    def get(self, context: AbstractContext, name: str) -> Any:
        return context


class Decorated(AbstractReference):

    def __init__(self, decorated_context: AbstractContext, resource_name: Optional[str] = None):
        super().__init__()
        self.decorated_context = decorated_context
        self.resource_name = resource_name

    def get(self, context: AbstractContext, name: str) -> Any:
        target = self.resource_name or name
        return self.decorated_context.get(target, context) if self.decorated_context.has(target, context) else None


class Self(AbstractReference):

    def get(self, context: AbstractContext, name: str) -> Any:
        return context.get(name)


class Method(AbstractReference):

    def __init__(self, resource_name: Union[str, AbstractReference], method_name: str):
        super().__init__()
        self.resource_name = resource_name
        self.method_name = method_name

    def get(self, context: AbstractContext, name: str) -> Any:
        target = self.resource_name.get(context, name) if isinstance(self.resource_name, AbstractReference) else context.get(self.resource_name)
        return getattr(target, self.method_name)


class Call(Method):

    def __init__(self, resource_name: Union[str, AbstractReference], method_name: str, parameters: Optional[Mapping[str, Any]]):
        super().__init__(resource_name, method_name)
        self.parameters = parameters
    
    def get(self, context, name):
        method = super().get(context, name)
        from logos_cdi.resources import Parameter
        return method(**Parameter(self.parameters).resolve(context, name))


class Group(AbstractReference):

    def __init__(self, pattern: str, lazy: bool = False):
        super().__init__()
        self.pattern = compile(pattern)
        self.cache = WeakKeyDictionary()
        self.resolution = ContextVar('resolution', default=None)
        self.lazy = lazy

    def _get(self, context: AbstractContext, name: str) -> Mapping[str, AbstractReference]:
        if context not in self.cache.keys():
            group = self.cache.setdefault(context, {})
            parent = context.parent()
            if parent is not None:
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
        return group if self.lazy else copy_context().run(self._resolve, group, context, name)
