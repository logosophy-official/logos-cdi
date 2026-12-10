from typing import Any, Mapping, Union
from threading import Lock
from weakref import WeakKeyDictionary
from logos_cdi.abstract import AbstractResource, AbstractContext, AbstractReference
from logos_cdi.util import safe_reference

class Parameter(AbstractResource):

    def __init__(self, value: Any):
        super().__init__()
        self._value = value

    def _recursive_resolve(self, value: Any, context: AbstractContext, name: str) -> Any:
        if isinstance(value, dict):
            return {item_key: self._recursive_resolve(item_value, context, name) for item_key, item_value in value.items()}
        if isinstance(value, list):
            return [self._recursive_resolve(item_value, context, name) for item_value in value]
        if isinstance(value, AbstractReference):
            return self._recursive_resolve(value.get(context, name), context, name)
        if isinstance(value, AbstractResource):
            return self._recursive_resolve(value.resolve(context, name), context, name)
        return value

    def resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any:
        return self._recursive_resolve(self._value, context, name)


class Service(AbstractResource):

    def __init__(self, class_or_factory: Union[AbstractReference, str], parameters: Mapping[str, Any]):
        super().__init__()
        from logos_cdi.references import Class
        self._class_or_factory = class_or_factory if isinstance(class_or_factory, AbstractReference) else Class(class_or_factory)
        self._parameters = parameters

    @safe_reference()
    def resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any:
        factory = self._class_or_factory.get(context, name)
        if isinstance(factory, type):
            instance = object.__new__(factory)
            yield instance
            parameters = Parameter(self._parameters).resolve(context, name)
            instance.__init__(**parameters)
        else:
            yield from factory(lambda: Parameter(self._parameters).resolve(context, name))


class Singleton(Service):

    def __init__(self, class_or_factory, parameters):
        super().__init__(class_or_factory, parameters)
        self.instance = None
        self.lock = Lock()

    def resolve(self, context, name='anonymous'):
        if self.instance is None:
            with self.lock:
                if self.instance is None:
                    application = context.get('application') if context.has('application') else context
                    for instance in Service.resolve.__wrapped__(self, application, name):
                        self.instance = instance
        return self.instance


class ContextSingleton(Service):

    def __init__(self, class_or_factory, parameters):
        super().__init__(class_or_factory, parameters)
        self.cache = WeakKeyDictionary()
        self.lock = Lock()

    def resolve(self, context, name='anonymous'):
        if context not in self.cache.keys():
            with self.lock:
                if context not in self.cache.keys():
                    for instance in Service.resolve.__wrapped__(self, context, name):
                        self.cache[context] = instance
        return self.cache[context]
