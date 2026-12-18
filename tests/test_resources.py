from threading import Barrier, Event, Thread

import gc
import weakref

import pytest

from logos_cdi.abstract import AbstractReference
from logos_cdi.container import Container
from logos_cdi.context import Context, ContextDecorator
from logos_cdi.references import CurrentContext, Reference, Self
from logos_cdi.resources import Parameter, Service, Singleton, ContextSingleton


class TestParameter:

    def test_simple_value(self):
        context = Context(Container({}))
        param = Parameter('hello')
        assert param.resolve(context) == 'hello'

    def test_int_value(self):
        context = Context(Container({}))
        assert Parameter(42).resolve(context) == 42

    def test_none_value(self):
        context = Context(Container({}))
        assert Parameter(None).resolve(context) is None

    def test_dict_value(self):
        context = Context(Container({}))
        result = Parameter({'a': 1, 'b': 2}).resolve(context)
        assert result == {'a': 1, 'b': 2}

    def test_list_value(self):
        context = Context(Container({}))
        result = Parameter([1, 2, 3]).resolve(context)
        assert result == [1, 2, 3]

    def test_nested_dict_and_list(self):
        context = Context(Container({}))
        value = {'items': [1, {'x': 'y'}], 'flag': True}
        result = Parameter(value).resolve(context)
        assert result == value

    def test_resolves_reference_in_dict(self):
        context = Context(Container({'foo': Parameter('bar')}))
        param = Parameter({'key': Reference('foo')})
        assert param.resolve(context) == {'key': 'bar'}

    def test_resolves_reference_in_list(self):
        context = Context(Container({'foo': Parameter('bar')}))
        param = Parameter([Reference('foo'), 'literal'])
        assert param.resolve(context) == ['bar', 'literal']

    def test_resolves_nested_references(self):
        context = Context(Container({
            'a': Parameter('A'),
            'b': Reference('a'),
        }))
        param = Parameter({'x': Reference('b')})
        assert param.resolve(context) == {'x': 'A'}

    def test_default_name_is_anonymous(self):
        context = Context(Container({}))
        assert Parameter('val').resolve(context) == 'val'


class SampleService:

    def __init__(self, name: str, count: int = 0):
        self.name = name
        self.count = count


class CustomNewService:

    def __new__(cls, name):
        instance = super().__new__(cls)
        instance.new_name = name
        return instance

    def __init__(self, name):
        self.name = name


class FailingService:
    attempts = 0

    def __init__(self):
        type(self).attempts += 1
        raise ValueError('boom')


class TestService:

    def test_resolve_with_string_class_path(self):
        context = Context(Container({}))
        service = Service(
            'tests.test_resources.SampleService',
            {'name': Parameter('test'), 'count': Parameter(5)},
        )
        result = service.resolve(context)
        assert isinstance(result, SampleService)
        assert result.name == 'test'
        assert result.count == 5

    def test_resolve_with_reference_class(self):
        context = Context(Container({
            'service_class': Parameter(SampleService),
        }))
        service = Service(
            Reference('service_class'),
            {'name': Parameter('ref')},
        )
        result = service.resolve(context)
        assert isinstance(result, SampleService)
        assert result.name == 'ref'

    def test_parameters_are_resolved(self):
        context = Context(Container({'base': Parameter('resolved')}))
        service = Service(
            'tests.test_resources.SampleService',
            {'name': Reference('base')},
        )
        result = service.resolve(context)
        assert result.name == 'resolved'

    def test_default_parameters(self):
        context = Context(Container({}))
        service = Service(
            'tests.test_resources.SampleService',
            {'name': Parameter('x')},
        )
        result = service.resolve(context)
        assert result.count == 0

    def test_resolve_with_direct_class(self):
        service = Service(SampleService, {'name': 'direct'})
        result = service.resolve(Context(Container({})))
        assert isinstance(result, SampleService)
        assert result.name == 'direct'

    def test_resolve_with_custom_new(self):
        service = Service('tests.test_resources.CustomNewService', {'name': 'custom'})
        result = service.resolve(Context(Container({})))
        assert result.new_name == 'custom'
        assert result.name == 'custom'

    def test_resolve_builtin_dict(self):
        service = Service('builtins.dict', {'name': 'built-in'})
        result = service.resolve(Context(Container({})))
        assert result == {'name': 'built-in'}


class SelfRefService:
    """Classe que recebe uma auto referência via Self()."""

    def __init__(self, ref):
        self.ref = ref


class ServiceA:
    def __init__(self, b):
        self.b = b


class ServiceB:
    def __init__(self, a):
        self.a = a


class TestServiceSelfReference:

    def test_self_reference_creates_circular_ref(self):
        context = Context(Container({
            's': Service('tests.test_resources.SelfRefService', {'ref': Self()}),
        }))
        s = context.get('s')
        assert isinstance(s, SelfRefService)
        assert s.ref is s  # auto referência circular

    def test_self_reference_via_application(self):
        from logos_cdi.application import Application, AbstractModule
        from logos_cdi.abstract import AbstractContext

        class Mod(AbstractModule):
            def define_context(self, context: AbstractContext) -> AbstractContext:
                return context.nested(Container({
                    'svc': Service('tests.test_resources.SelfRefService', {'ref': Self()}),
                }))

        app = Application(modules=[Mod()])
        svc = app.get('svc')
        assert svc.ref is svc

    def test_each_resolve_returns_new_instance(self):
        context = Context(Container({
            's': Service('tests.test_resources.SelfRefService', {'ref': Self()}),
        }))
        s1 = context.get('s')
        s2 = context.get('s')
        assert s1 is not s2
        assert s1.ref is s1
        assert s2.ref is s2


class TestServiceFactory:

    def test_factory_function_receives_lazy_params(self):
        """Quando factory não é classe, recebe callable para parâmetros lazy."""
        def my_factory(resolve_params):
            params = resolve_params()
            yield params['name'].upper()

        context = Context(Container({
            'factory': Parameter(my_factory),
            'svc': Service(Reference('factory'), {'name': Parameter('hello')}),
        }))
        result = context.get('svc')
        assert result == 'HELLO'

    def test_factory_with_lazy_params_not_resolved_until_called(self):
        """A callable de parâmetros só é resolvida quando a factory a chama."""
        resolved = {'called': False}

        def my_factory(resolve_params):
            def lazy():
                resolved['called'] = True
                return resolve_params()
            yield lazy

        context = Context(Container({
            'factory': Parameter(my_factory),
            'svc': Service(Reference('factory'), {'x': Parameter(1)}),
        }))
        result = context.get('svc')
        # O resultado é a própria callable lazy (último yield)
        assert callable(result)
        assert resolved['called'] is False  # ainda não foi chamada
        params = result()
        assert resolved['called'] is True
        assert params == {'x': 1}

    def test_regular_factory_returns_value(self):
        def my_factory(resolve_params):
            return resolve_params()['name'].upper()

        context = Context(Container({
            'factory': Parameter(my_factory),
            'svc': Service(Reference('factory'), {'name': Parameter('hello')}),
        }))
        assert context.get('svc') == 'HELLO'

    def test_direct_regular_factory(self):
        service = Service(lambda resolve_params: resolve_params()['name'].upper(), {'name': Parameter('hello')})
        assert service.resolve(Context(Container({}))) == 'HELLO'

    def test_none_result_raises(self):
        service = Service(lambda resolve_params: None, {})
        with pytest.raises(ValueError, match='Service resolution returned None'):
            service.resolve(Context(Container({})))


class TestServiceMutualReference:

    def test_two_services_referencing_each_other(self):
        """Serviço A depende de B e B depende de A — ciclo entre serviços."""
        context = Context(Container({
            'a': Service('tests.test_resources.ServiceA', {'b': Reference('b')}),
            'b': Service('tests.test_resources.ServiceB', {'a': Reference('a')}),
        }))
        a = context.get('a')
        assert isinstance(a, ServiceA)
        assert isinstance(a.b, ServiceB)
        # b.a deve ser a instância de a (ciclo quebrado pelo safe_reference)
        assert a.b.a is a


class ContextHolder:
    """Guarda o contexto recebido na injeção."""

    def __init__(self, ctx):
        self.ctx = ctx


class TestSingleton:

    def test_returns_same_instance_on_multiple_resolves(self):
        context = Context(Container({
            's': Singleton('tests.test_resources.SampleService', {'name': Parameter('x')}),
        }))
        assert context.get('s') is context.get('s')

    def test_none_result_raises(self):
        calls = 0

        def factory(lazy):
            nonlocal calls
            calls += 1
            return None

        context = Context(Container({'s': Singleton(factory, {})}))

        for _ in range(2):
            with pytest.raises(ValueError, match='Service resolution returned None'):
                context.get('s')
        assert calls == 2

    def test_instance_has_resolved_parameters(self):
        context = Context(Container({
            's': Singleton('tests.test_resources.SampleService', {'name': Parameter('cached'), 'count': Parameter(7)}),
        }))
        s = context.get('s')
        assert s.name == 'cached'
        assert s.count == 7

    def test_resolves_references_in_parameters(self):
        context = Context(Container({
            'base': Parameter('from-ref'),
            's': Singleton('tests.test_resources.SampleService', {'name': Reference('base')}),
        }))
        assert context.get('s').name == 'from-ref'

    def test_self_reference_circular(self):
        context = Context(Container({
            's': Singleton('tests.test_resources.SelfRefService', {'ref': Self()}),
        }))
        s = context.get('s')
        assert s.ref is s

    def test_mutual_reference_between_singletons(self):
        """Singleton A depende de B e B depende de A — ciclo entre singletons."""
        context = Context(Container({
            'a': Singleton('tests.test_resources.ServiceA', {'b': Reference('b')}),
            'b': Singleton('tests.test_resources.ServiceB', {'a': Reference('a')}),
        }))
        a = context.get('a')
        assert isinstance(a, ServiceA)
        assert isinstance(a.b, ServiceB)
        assert a.b.a is a
        # cache: segunda chamada retorna as mesmas instâncias
        assert context.get('a') is a
        assert context.get('b') is a.b

    def test_thread_safety(self):
        context = Context(Container({
            's': Singleton('tests.test_resources.SampleService', {'name': Parameter('t')}),
        }))
        results = []
        def worker():
            results.append(context.get('s'))
        threads = [Thread(target=worker) for _ in range(20)]
        for t in threads: t.start()
        for t in threads: t.join()
        assert all(r is results[0] for r in results)

    def test_does_not_expose_partial_instance_to_other_threads(self):
        initializing = Event()
        finish_initialization = Event()
        second_started = Event()
        second_returned = Event()
        results = []

        class SlowService:
            def __init__(self):
                initializing.set()
                finish_initialization.wait()

        context = Context(Container({'s': Singleton(SlowService, {})}))

        def resolve_first():
            results.append(context.get('s'))

        def resolve_second():
            second_started.set()
            results.append(context.get('s'))
            second_returned.set()

        first = Thread(target=resolve_first)
        second = Thread(target=resolve_second)
        first.start()
        try:
            assert initializing.wait(1)
            second.start()
            assert second_started.wait(1)
            assert not second_returned.wait(0.05)
        finally:
            finish_initialization.set()
            first.join(1)
            if second.ident is not None:
                second.join(1)

        assert not first.is_alive()
        assert not second.is_alive()
        assert second_returned.is_set()
        assert len(results) == 2
        assert results[0] is results[1]

    def test_independent_singletons_resolve_concurrently(self):
        barrier = Barrier(2)
        results = []
        errors = []

        class IndependentService:
            def __init__(self):
                barrier.wait(2)

        context = Context(Container({
            'a': Singleton(IndependentService, {}),
            'b': Singleton(IndependentService, {}),
        }))

        def resolve(name):
            try:
                results.append(context.get(name))
            except Exception as exc:
                errors.append(exc)

        threads = [Thread(target=resolve, args=(name,), daemon=True) for name in ('a', 'b')]
        for thread in threads: thread.start()
        for thread in threads: thread.join(2)

        assert all(not thread.is_alive() for thread in threads)
        assert not errors
        assert len(results) == 2
        assert results[0] is not results[1]

    def test_init_failure_does_not_cache_partial_instance(self):
        FailingService.attempts = 0
        context = Context(Container({
            's': Singleton('tests.test_resources.FailingService', {}),
        }))
        for _ in range(2):
            with pytest.raises(ValueError, match='boom'):
                context.get('s')
        assert FailingService.attempts == 2

    def test_singleton_resolves_with_application_context(self):
        """Singleton resolve classe e parâmetros com a Application, não com o contexto corrente."""
        from logos_cdi.application import Application, AbstractModule
        from logos_cdi.abstract import AbstractContext
        from logos_cdi.references import CurrentContext

        class Mod(AbstractModule):
            def define_context(self, context: AbstractContext) -> AbstractContext:
                return context.nested(Container({
                    'origin': Parameter('app-value'),
                    's': Singleton('tests.test_resources.ContextHolder', {'ctx': CurrentContext()}),
                }))

        app = Application(modules=[Mod()])
        child = app.nested(Container({'origin': Parameter('child-value')}))
        s = child.get('s')
        assert isinstance(s, ContextHolder)
        assert isinstance(s.ctx, ContextDecorator)
        assert s.ctx.get('origin') == 'app-value'

    def test_singleton_ignores_child_shadowing(self):
        """Parâmetros do Singleton resolvem no nível da Application, ignorando shadowing do filho."""
        from logos_cdi.application import Application, AbstractModule
        from logos_cdi.abstract import AbstractContext

        class Mod(AbstractModule):
            def define_context(self, context: AbstractContext) -> AbstractContext:
                return context.nested(Container({
                    'base': Parameter('app-value'),
                    's': Singleton('tests.test_resources.SampleService', {'name': Reference('base')}),
                }))

        app = Application(modules=[Mod()])
        child = app.nested(Container({'base': Parameter('child-value')}))
        assert child.get('s').name == 'app-value'

    def test_singleton_shared_between_child_contexts(self):
        """O mesmo singleton resolvido de filhos diferentes é a mesma instância."""
        from logos_cdi.application import Application, AbstractModule
        from logos_cdi.abstract import AbstractContext

        class Mod(AbstractModule):
            def define_context(self, context: AbstractContext) -> AbstractContext:
                return context.nested(Container({
                    's': Singleton('tests.test_resources.SampleService', {'name': Parameter('shared')}),
                }))

        app = Application(modules=[Mod()])
        child1 = app.nested(Container({'a': Parameter(1)}))
        child2 = app.nested(Container({'a': Parameter(2)}))
        assert child1.get('s') is child2.get('s') is app.get('s')


class TestContextSingleton:

    def test_same_context_returns_same_instance(self):
        context = Context(Container({
            's': ContextSingleton('tests.test_resources.SampleService', {'name': Parameter('ctx')}),
        }))
        assert context.get('s') is context.get('s')

    def test_different_contexts_get_different_instances(self):
        resource = ContextSingleton('tests.test_resources.SampleService', {'name': Parameter('x')})
        root = Context(Container({'s': resource}))
        child = root.nested(Container({'s': resource}))
        assert root.get('s') is not child.get('s')
        assert root.get('s').name == 'x'
        assert child.get('s').name == 'x'

    def test_resolution_uses_current_context(self):
        """Diferente do Singleton: resolve com o contexto corrente, respeitando shadowing."""
        resource = ContextSingleton('tests.test_resources.SampleService', {'name': Reference('base')})
        root = Context(Container({
            'base': Parameter('root-value'),
            's': resource,
        }))
        child = root.nested(Container({
            'base': Parameter('child-value'),
            's': resource,
        }))
        assert root.get('s').name == 'root-value'
        assert child.get('s').name == 'child-value'

    def test_child_resolution_creates_own_instance(self):
        """A resolução usa o contexto de origem do lookup: o filho cria a própria instância."""
        resource = ContextSingleton('tests.test_resources.SampleService', {'name': Parameter('n')})
        root = Context(Container({'s': resource}))
        child = root.nested(Container({}))
        assert child.get('s') is not root.get('s')
        assert child.get('s') is child.get('s')

    def test_circular_reference_with_self(self):
        context = Context(Container({
            'n': ContextSingleton('tests.test_resources.SelfRefService', {'ref': Self()}),
        }))
        node = context.get('n')
        assert node.ref is node
        assert context.get('n') is node

    def test_circular_reference_between_context_singletons(self):
        resource_a = ContextSingleton('tests.test_resources.ServiceA', {'b': Reference('b')})
        resource_b = ContextSingleton('tests.test_resources.ServiceB', {'a': Reference('a')})
        context = Context(Container({'a': resource_a, 'b': resource_b}))
        a = context.get('a')
        assert a.b.a is a

    def test_cache_is_per_resource_per_context(self):
        resource = ContextSingleton('tests.test_resources.SampleService', {'name': Parameter('x')})
        other = ContextSingleton('tests.test_resources.SampleService', {'name': Parameter('x')})
        context = Context(Container({'s': resource, 'o': other}))
        assert context.get('s') is not context.get('o')

    def test_none_result_raises(self):
        calls = 0

        def factory(lazy):
            nonlocal calls
            calls += 1
            return None

        context = Context(Container({'s': ContextSingleton(factory, {})}))

        for _ in range(2):
            with pytest.raises(ValueError, match='Service resolution returned None'):
                context.get('s')
        assert calls == 2

    def test_init_failure_does_not_cache_partial_instance(self):
        FailingService.attempts = 0
        context = Context(Container({
            's': ContextSingleton('tests.test_resources.FailingService', {}),
        }))
        for _ in range(2):
            with pytest.raises(ValueError, match='boom'):
                context.get('s')
        assert FailingService.attempts == 2

    def test_current_context_decorator_allows_context_collection(self):
        resource = ContextSingleton(ContextHolder, {'ctx': CurrentContext()})
        root = Context(Container({'holder': resource}))
        child = root.nested(Container({}))
        holder = child.get('holder')
        child_ref = weakref.ref(child)

        assert isinstance(holder.ctx, ContextDecorator)
        del holder
        del child
        gc.collect()

        assert child_ref() is None
        assert len(resource.cache) == 0
