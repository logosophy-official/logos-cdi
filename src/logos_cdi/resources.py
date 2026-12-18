from typing import Any, Callable, Mapping, Union
from threading import Lock, RLock, local
from types import GeneratorType
from weakref import WeakKeyDictionary
from logos_cdi.abstract import AbstractResource, AbstractContext, AbstractReference
from logos_cdi.references import Class
from logos_cdi.util import safe_reference

_singleton_resolution_lock = RLock()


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

    def __init__(self, class_or_factory: Union[AbstractReference, str, Callable[..., Any]], parameters: Mapping[str, Any]):
        super().__init__()
        self._class_or_factory = Class(class_or_factory) if isinstance(class_or_factory, str) else class_or_factory
        self._parameters = parameters

    @safe_reference()
    def resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any:
        last_value = None
        for value in self._resolve(context, name):
            last_value = value
            yield value
        if last_value is None:
            raise ValueError('Service resolution returned None')

    def _resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any:
        factory = self._class_or_factory.get(context, name) if isinstance(self._class_or_factory, AbstractReference) else self._class_or_factory
        if isinstance(factory, type):
            if factory.__new__ is object.__new__:
                instance = object.__new__(factory)
                yield instance
                parameters = Parameter(self._parameters).resolve(context, name)
                instance.__init__(**parameters)
            else:
                parameters = Parameter(self._parameters).resolve(context, name)
                yield factory(**parameters)
        else:
            result = factory(lambda: Parameter(self._parameters).resolve(context, name))
            if isinstance(result, GeneratorType):
                yield from result
            else:
                yield result


class Singleton(Service):

    def __init__(self, class_or_factory, parameters):
        super().__init__(class_or_factory, parameters)
        self.instance = None
        self.lock = _singleton_resolution_lock
        self._partial = local()

    def resolve(self, context, name='anonymous'):
        partial = getattr(self._partial, 'instance', None)
        if partial is not None:
            return partial
        if self.instance is not None:
            return self.instance
        with self.lock:
            if self.instance is None:
                application = context.get('application') if context.has('application') else context
                try:
                    for instance in Service.resolve.__wrapped__(self, application, name):
                        self._partial.instance = instance
                    self.instance = self._partial.instance
                except BaseException:
                    self.instance = None
                    raise
                finally:
                    self._partial.instance = None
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
                    try:
                        for instance in Service.resolve.__wrapped__(self, context, name):
                            self.cache[context] = instance
                    except BaseException:
                        self.cache.pop(context, None)
                        raise
        return self.cache[context]
