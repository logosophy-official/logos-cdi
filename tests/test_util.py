import pytest

from logos_cdi.util import safe_reference


class TestSafeReferenceBasic:

    def test_returns_last_yielded_value(self):
        class Obj:
            @safe_reference()
            def run(self):
                yield 'first'
                yield 'second'
                yield 'final'

        obj = Obj()
        assert obj.run() == 'final'

    def test_single_yield(self):
        class Obj:
            @safe_reference()
            def run(self):
                yield 42

        assert Obj().run() == 42

    def test_preserves_function_metadata(self):
        class Obj:
            @safe_reference()
            def my_method(self):
                """docstring"""
                yield 1

        assert Obj.my_method.__name__ == 'my_method'
        assert Obj.my_method.__doc__ == 'docstring'

    def test_passes_args_and_kwargs(self):
        class Obj:
            @safe_reference()
            def run(self, a, b=None):
                yield (a, b)

        obj = Obj()
        assert obj.run(1, b=2) == (1, 2)


class TestSafeReferenceCycle:

    def test_recursive_call_returns_partial_value(self):
        """Durante a execução, uma chamada recursiva recebe o valor parcial (último yield)."""
        class Obj:
            def __init__(self):
                self.recursive_result = None

            @safe_reference()
            def run(self):
                partial = object()
                yield partial
                # Simula ciclo: chama run() de novo durante a execução
                self.recursive_result = self.run()
                yield 'done'

        obj = Obj()
        result = obj.run()
        assert result == 'done'
        # A chamada recursiva deve ter recebido o valor parcial (o primeiro yield)
        assert obj.recursive_result is not None
        assert obj.recursive_result is not 'done'  # não é o valor final

    def test_cycle_returns_exact_partial_object(self):
        """O valor retornado na chamada recursiva é o mesmo objeto do yield parcial."""
        partial_obj = object()
        captured = {}

        class Obj:
            @safe_reference()
            def run(self):
                yield partial_obj
                captured['recursive'] = self.run()
                yield 'final'

        obj = Obj()
        obj.run()
        assert captured['recursive'] is partial_obj


class TestSafeReferenceReset:

    def test_contextvar_reset_after_execution(self):
        """Após a execução, o ContextVar é resetado — nova chamada re-executa do zero."""
        call_count = {'n': 0}

        class Obj:
            @safe_reference()
            def run(self):
                call_count['n'] += 1
                yield call_count['n']

        obj = Obj()
        first = obj.run()
        second = obj.run()
        assert first == 1
        assert second == 2  # re-executou, não retornou cache

    def test_contextvar_reset_after_exception(self):
        """Mesmo se o generator levantar exceção, o ContextVar é resetado (finally)."""
        class Obj:
            @safe_reference()
            def run(self, should_fail=False):
                yield 'partial'
                if should_fail:
                    raise ValueError('boom')
                yield 'ok'

        obj = Obj()
        with pytest.raises(ValueError):
            obj.run(should_fail=True)
        # Nova chamada deve funcionar normalmente
        assert obj.run() == 'ok'


class TestSafeReferenceInstanceIsolation:

    def test_different_instances_have_separate_state(self):
        """WeakKeyDictionary isola o estado por instância."""
        class Obj:
            def __init__(self, val):
                self.val = val

            @safe_reference()
            def run(self):
                yield self.val

        a = Obj('A')
        b = Obj('B')
        assert a.run() == 'A'
        assert b.run() == 'B'

    def test_same_instance_shares_state_during_cycle(self):
        class Obj:
            @safe_reference()
            def run(self):
                yield 'shared'
                yield 'final'

        obj = Obj()
        assert obj.run() == 'final'


class TestSafeReferenceMultipleYields:

    def test_returns_last_of_many_yields(self):
        class Obj:
            @safe_reference()
            def run(self):
                for i in range(10):
                    yield i

        assert Obj().run() == 9

    def test_partial_is_latest_yield_at_cycle_time(self):
        """Se há múltiplos yields antes do ciclo, o valor parcial é o último yield até ali."""
        captured = {}

        class Obj:
            @safe_reference()
            def run(self):
                yield 1
                yield 2
                captured['partial'] = self.run()  # ciclo aqui: deve receber 2
                yield 3

        obj = Obj()
        result = obj.run()
        assert result == 3
        assert captured['partial'] == 2
