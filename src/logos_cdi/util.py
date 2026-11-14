from functools import wraps
from weakref import WeakKeyDictionary
from contextvars import ContextVar, copy_context


def safe_reference():
    references = WeakKeyDictionary()
    def decorator(func):
        @wraps(func)
        def wrapper(instance, *args, **kwargs):
            reference = references.setdefault(instance, ContextVar('reference', default=None))
            if reference.get() is None:
                try:
                    for item in func(instance, *args, **kwargs):
                        reference.set(item)
                    return reference.get()
                finally:
                    reference.set(None)
            return reference.get()
        return wrapper
    return decorator