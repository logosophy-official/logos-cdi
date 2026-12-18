from weakref import WeakSet, ref
from typing import Optional, Iterable, Mapping, Any, Type
from logos_cdi.abstract import AbstractContext, AbstractContainer, AbstractResource
from logos_cdi.error import ContextExpiredError, ResourceNotFoundException


class Context(AbstractContext):

    def __init__(self, container: AbstractContainer, parent: Optional[AbstractContext] = None):
        super().__init__()
        self._container = container
        self._parent = parent
        self._children = WeakSet()

    def nested(self, container: AbstractContainer, type: Optional[Type[AbstractContext]] = None) -> AbstractContext:
        if type is None:
            type = self.__class__
        new = type(container, self)
        self._children.add(new)
        return new

    def parent(self) -> Optional[AbstractContext]:
        return self._parent

    def children(self) -> Iterable[AbstractContext]:
        return [child for child in self._children]

    def has(self, name: str, context: Optional[AbstractContext] = None) -> bool:
        return self._container.has(name, context or self) or self._parent is not None and self._parent.has(name, context or self)

    def get(self, name: str, context: Optional[AbstractContext] = None) -> Any:
        if self._container.has(name, context or self):
            return self._container.get(name, context or self)
        if self._parent is not None and self._parent.has(name, context or self):
            return self._parent.get(name, context or self)
        raise ResourceNotFoundException(name, context or self)

    def resources(self, context: Optional[AbstractContext] = None) -> Mapping[str, AbstractResource]:
        return self._container.resources(context or self)


class ContextDecorator(AbstractContext):

    def __init__(self, context: AbstractContext):
        super().__init__()
        self._ref = ref(context)

    def _get_context(self) -> AbstractContext:
        context = self._ref()
        if context is None: raise ContextExpiredError('Context has expired')
        return context

    def nested(self, container: AbstractContainer, type: Optional[Type[AbstractContext]] = None) -> AbstractContext:
        return self._get_context().nested(container, type=type)

    def parent(self) -> Optional[AbstractContext]:
        return self._get_context().parent()

    def children(self) -> Iterable[AbstractContext]:
        return self._get_context().children()

    def has(self, name: str, context: Optional[AbstractContext] = None) -> bool:
        return self._get_context().has(name, context)

    def get(self, name: str, context: Optional[AbstractContext] = None) -> Any:
        return self._get_context().get(name, context)

    def resources(self, context: Optional[AbstractContext] = None) -> Mapping[str, AbstractResource]:
        return self._get_context().resources(context)

