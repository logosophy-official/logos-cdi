from logos_cdi.abstract import AbstractContainer, AbstractResource, AbstractContext
from typing import Mapping, Any

from logos_cdi.error import ResourceNotFoundException


class Container(AbstractContainer):

    def __init__(self, resources: Mapping[str, AbstractResource]):
        super().__init__()
        self._resources = resources

    def has(self, name: str, context: AbstractContext) -> bool:
        return name in self._resources.keys()

    def get(self, name: str, context: AbstractContext) -> Any:
        resource = self._resources.get(name)
        if resource is None: raise ResourceNotFoundException(name, self)
        return resource.resolve(
            context = context,
            name = name,
        )

    def resources(self, context: AbstractContext) -> Mapping[str, AbstractResource]:
        return {resource_name: resource_instance for resource_name, resource_instance in self._resources.items()}

