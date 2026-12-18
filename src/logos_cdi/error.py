from logos_cdi.abstract import AbstractContainer


class CDIException(Exception):

    def __init__(self, message: str, container: AbstractContainer) -> None:
        super().__init__(message)
        self.container = container


class ContextExpiredError(RuntimeError):
    pass


class ResourceNotFoundException(CDIException):

    def __init__(self, resource_name: str, container: AbstractContainer) -> None:
        super().__init__(f"Resource {resource_name} not found", container)
        self.resource_name = resource_name
