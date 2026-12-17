from importlib import import_module
from inspect import currentframe, getframeinfo
from pathlib import Path
from os.path import dirname
from abc import ABC, abstractmethod
from typing import Iterable, Optional, Mapping, Any, Type
from logos_cdi.abstract import AbstractContext, AbstractResource, AbstractContainer
from logos_cdi.container import Container
from logos_cdi.context import Context
from logos_cdi.resources import Parameter
from logos_cdi.references import CurrentContext


class AbstractModule(ABC):

    def __init__(self):
        self.dirname = Path(dirname(import_module(self.__class__.__module__).__file__))

    @abstractmethod
    def define_context(self, context: AbstractContext) -> AbstractContext: ...



class Application(AbstractModule, AbstractContext):

    def __init__(self, modules: Iterable[AbstractModule]) -> None:
        super().__init__()
        self.dirname = Path(getframeinfo(currentframe().f_back).filename)
        self.modules = modules
        self._context = self.define_context(Context(Container({
            'application': Parameter(self),
            'context': CurrentContext()
        })))

    def define_context(self, context: AbstractContext) -> AbstractContext:
        for module in self.modules:
            context = module.define_context(context)
        return context

    def nested(self, container: AbstractContainer, type: Optional[Type[AbstractContext]] = None) -> AbstractContext:
        return self._context.nested(container, type=type)

    def parent(self) -> Optional[AbstractContext]:
        return self._context

    def children(self) -> Iterable[AbstractContext]:
        return self._context.children()

    def has(self, name: str, context: Optional[AbstractContext] = None) -> bool:
        return self._context.has(name, context)

    def get(self, name: str, context: Optional[AbstractContext] = None) -> Any:
        return self._context.get(name, context)

    def resources(self, context: Optional[AbstractContext] = None) -> Mapping[str, AbstractResource]:
        return self._context.resources(context)

