from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any, Mapping, Optional, Iterable, Type


class AbstractContainer(ABC):

    @abstractmethod
    def has(self, name: str, context: AbstractContext) -> bool: ...

    @abstractmethod
    def get(self, name: str, context: AbstractContext) -> Any: ...

    @abstractmethod
    def resources(self, context: AbstractContext) -> Mapping[str, AbstractResource]: ...


class AbstractContext(AbstractContainer):

    @abstractmethod
    def nested(self, container: AbstractContainer, type: Optional[Type[AbstractContext]] = None) -> AbstractContext: ...

    @abstractmethod
    def parent(self) -> Optional[AbstractContext]: ...

    @abstractmethod
    def children(self) -> Iterable[AbstractContext]: ...

    @abstractmethod
    def has(self, name: str, context: Optional[AbstractContext] = None) -> bool:
        pass

    @abstractmethod
    def get(self, name: str, context: Optional[AbstractContext] = None) -> Any:
        pass

    @abstractmethod
    def resources(self, context: Optional[AbstractContext] = None) -> Mapping[str, AbstractResource]:
        pass


class AbstractResource(ABC):

    @abstractmethod
    def resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any: ...


class AbstractReference(AbstractResource):

    @abstractmethod
    def get(self, context: AbstractContext, name: str) -> Any: ...

    def resolve(self, context: AbstractContext, name: str = 'anonymous') -> Any:
        return self.get(context, name)
