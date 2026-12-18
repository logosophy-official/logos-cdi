import pytest

from logos_cdi.abstract import AbstractContext
from logos_cdi.container import Container
from logos_cdi.context import Context, ContextDecorator
from logos_cdi.error import ResourceNotFoundException
from logos_cdi.references import (
    Class, Reference, CurrentContext, Decorated, Self, Method, Call, Group, Parent,
)
from logos_cdi.resources import Parameter, Service


class TestClass:

    def test_resolve_builtin_class(self):
        context = Context(Container({}))
        ref = Class('builtins.dict')
        assert ref.get(context, 'any_name') is dict

    def test_resolve_custom_class(self):
        context = Context(Container({}))
        ref = Class('logos_cdi.resources.Parameter')
        assert ref.get(context, 'any_name') is Parameter

    def test_resolve_via_container(self):
        context = Context(Container({
            'my_class': Class('builtins.list'),
        }))
        assert context.get('my_class') is list


class TestReference:

    def test_resolve_existing_resource(self):
        context = Context(Container({'foo': Parameter('bar')}))
        ref = Reference('foo')
        assert ref.get(context, 'test') == 'bar'

    def test_resolve_missing_raises(self):
        context = Context(Container({}))
        ref = Reference('missing')
        with pytest.raises(ResourceNotFoundException):
            ref.get(context, 'test')

    def test_chained_references(self):
        context = Context(Container({
            'a': Parameter('value'),
            'b': Reference('a'),
            'c': Reference('b'),
        }))
        assert context.get('c') == 'value'


class TestCurrentContext:

    def test_returns_weak_decorator_by_default(self):
        context = Context(Container({}))
        ref = CurrentContext()
        decorated = ref.get(context, 'test')
        assert isinstance(decorated, ContextDecorator)
        assert decorated is not context

    def test_returns_context_when_weak_is_false(self):
        context = Context(Container({}))
        ref = CurrentContext(weak=False)
        assert ref.get(context, 'test') is context


class TestSelf:

    def test_returns_value_from_same_context(self):
        context = Context(Container({'key': Parameter('val')}))
        ref = Self()
        assert ref.get(context, 'key') == 'val'


class Greeter:

    def hello(self):
        return 'hello!'

    def bye(self):
        return 'bye!'

    def greet(self, name):
        return f'hello {name}!'

    @property
    def name(self):
        return 'greeter'


class TestMethod:

    def test_returns_bound_method(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
        }))
        ref = Method('greeter', 'hello')
        method = ref.get(context, 'test')
        assert callable(method)
        assert method() == 'hello!'

    def test_returns_property(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
        }))
        ref = Method('greeter', 'name')
        assert ref.get(context, 'test') == 'greeter'

    def test_via_container(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
            'say_hello': Method('greeter', 'hello'),
            'say_bye': Method('greeter', 'bye'),
        }))
        assert context.get('say_hello')() == 'hello!'
        assert context.get('say_bye')() == 'bye!'

    def test_missing_resource_raises(self):
        context = Context(Container({}))
        ref = Method('nonexistent', 'method')
        with pytest.raises(ResourceNotFoundException):
            ref.get(context, 'test')

    def test_missing_attribute_raises(self):
        context = Context(Container({
            'obj': Parameter(object()),
        }))
        ref = Method('obj', 'nonexistent_attr')
        with pytest.raises(AttributeError):
            ref.get(context, 'test')

    def test_resolves_resource_through_reference_chain(self):
        context = Context(Container({
            'alias': Reference('greeter'),
            'greeter': Parameter(Greeter()),
            'hi': Method('alias', 'hello'),
        }))
        assert context.get('hi')() == 'hello!'


class TestCall:

    def test_calls_method_with_literal_parameters(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
        }))
        ref = Call('greeter', 'greet', {'name': 'logos'})
        assert ref.get(context, 'test') == 'hello logos!'

    def test_calls_method_without_parameters(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
        }))
        ref = Call('greeter', 'hello', {})
        assert ref.get(context, 'test') == 'hello!'

    def test_calls_method_with_none_parameters(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
        }))
        ref = Call('greeter', 'hello', None)
        assert ref.get(context, 'test') == 'hello!'

    def test_resolves_reference_parameters(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
            'parameter.name': Parameter('world'),
        }))
        ref = Call('greeter', 'greet', {'name': Reference('parameter.name')})
        assert ref.get(context, 'test') == 'hello world!'

    def test_via_container(self):
        context = Context(Container({
            'greeter': Parameter(Greeter()),
            'greeting': Call('greeter', 'greet', {'name': 'container'}),
        }))
        assert context.get('greeting') == 'hello container!'

    def test_missing_resource_raises(self):
        context = Context(Container({}))
        ref = Call('nonexistent', 'greet', {})
        with pytest.raises(ResourceNotFoundException):
            ref.get(context, 'test')


class TestDecorated:

    def test_delegates_to_decorated_context(self):
        # Decorated.get(context, name) calls decorated_context.get(name, context)
        # So the resource name must exist in the decorated context too
        inner = Context(Container({'shared': Parameter('inner_val')}))
        outer = Context(Container({
            'shared': Parameter('outer_val'),
            'ref': Decorated(inner),
        }))
        # 'ref' resolves via Decorated -> inner.get('ref') -> not found
        # Instead, register Decorated under the same name as in inner:
        outer2 = Context(Container({
            'shared': Decorated(inner),
        }))
        assert outer2.get('shared') == 'inner_val'

    def test_decorated_missing_in_decorated_returns_none(self):
        inner = Context(Container({}))
        context = Context(Container({'x': Decorated(inner)}))
        assert context.get('x') is None


class TestGroup:

    def test_group_matches_pattern(self):
        context = Context(Container({
            'app.host': Parameter('localhost'),
            'app.port': Parameter(8080),
            'other.key': Parameter('ignored'),
        }))
        group = Group(r'app\.(?P<name>.*)')
        result = group.get(context, 'test')
        assert result == {'host': 'localhost', 'port': 8080}

    def test_group_lazy_returns_references(self):
        context = Context(Container({
            'app.host': Parameter('localhost'),
        }))
        group = Group(r'app\.(?P<name>.*)', lazy=True)
        result = group.get(context, 'test')
        assert 'host' in result
        assert isinstance(result['host'], Reference)

    def test_group_lazy_result_does_not_expose_cache(self):
        context = Context(Container({
            'app.host': Parameter('localhost'),
        }))
        group = Group(r'app\.(?P<name>.*)', lazy=True)
        first = group.get(context, 'test')
        first.clear()

        second = group.get(context, 'test')

        assert first is not second
        assert set(second) == {'host'}

    def test_group_includes_parent_resources(self):
        parent = Context(Container({
            'app.parent_key': Parameter('parent_val'),
        }))
        child = parent.nested(Container({
            'app.child_key': Parameter('child_val'),
        }))
        group = Group(r'app\.(?P<name>.*)')
        result = group.get(child, 'test')
        assert result['parent_key'] == 'parent_val'
        assert result['child_key'] == 'child_val'

    def test_group_self_reference(self):
        context = Context(Container({
            'parameter.foo': Parameter('foo'),
            'parameter.group': Group(r'parameter\.(?P<name>.*)'),
        }))
        result = context.get('parameter.group')
        assert result['foo'] == 'foo'
        assert result['group'] is result  # circular self-reference

    def test_group_empty_when_no_match(self):
        context = Context(Container({
            'other.key': Parameter('val'),
        }))
        group = Group(r'app\.(?P<name>.*)')
        result = group.get(context, 'test')
        assert result == {}

    def test_group_via_container(self):
        context = Context(Container({
            'db.host': Parameter('localhost'),
            'db.port': Parameter(5432),
            'db.group': Group(r'db\.(?P<name>.*)'),
        }))
        result = context.get('db.group')
        assert result['host'] == 'localhost'
        assert result['port'] == 5432
        assert result['group'] is result

    def test_group_resolves_reference_values(self):
        context = Context(Container({
            'cfg.a': Parameter('A'),
            'cfg.b': Reference('cfg.a'),
            'cfg.group': Group(r'cfg\.(?P<name>.*)'),
        }))
        result = context.get('cfg.group')
        assert result['a'] == 'A'
        assert result['b'] == 'A'


class TestGroupCurrentOnly:

    def test_default_includes_parent_resources(self):
        root = Context(Container({'app.a': Parameter('a')}))
        child = root.nested(Container({
            'app.b': Parameter('b'),
            'group.all': Group(r'app\.(?P<name>.*)'),
        }))
        assert child.get('group.all') == {'a': 'a', 'b': 'b'}

    def test_current_only_excludes_parent_resources(self):
        root = Context(Container({'app.a': Parameter('a')}))
        child = root.nested(Container({
            'app.b': Parameter('b'),
            'group.own': Group(r'app\.(?P<name>.*)', current_only=True),
        }))
        assert child.get('group.own') == {'b': 'b'}

    def test_current_only_root_context(self):
        root = Context(Container({
            'app.a': Parameter('a'),
            'group.own': Group(r'app\.(?P<name>.*)', current_only=True),
        }))
        assert root.get('group.own') == {'a': 'a'}

    def test_current_only_with_lazy(self):
        root = Context(Container({'app.a': Parameter('a')}))
        child = root.nested(Container({
            'app.b': Parameter('b'),
            'group.own': Group(r'app\.(?P<name>.*)', lazy=True, current_only=True),
        }))
        group = child.get('group.own')
        assert set(group.keys()) == {'b'}
        assert group['b'].get(child, 'group.own') == 'b'

    def test_current_only_does_not_affect_default_group(self):
        root = Context(Container({'app.a': Parameter('a')}))
        child = root.nested(Container({
            'app.b': Parameter('b'),
            'group.own': Group(r'app\.(?P<name>.*)', current_only=True),
            'group.all': Group(r'app\.(?P<name>.*)'),
        }))
        assert child.get('group.own') == {'b': 'b'}
        assert child.get('group.all') == {'a': 'a', 'b': 'b'}


class TestParent:

    def test_delegates_to_parent_by_name(self):
        parent = Context(Container({'shared': Parameter('parent_val')}))
        child = parent.nested(Container({'shared': Parent()}))
        assert child.get('shared') == 'parent_val'

    def test_returns_none_when_name_missing_in_parent(self):
        parent = Context(Container({}))
        child = parent.nested(Container({'x': Parent()}))
        assert child.get('x') is None

    def test_returns_none_on_root_context(self):
        root = Context(Container({'x': Parent()}))
        assert root.get('x') is None

    def test_parent_walks_grandparent_hierarchy(self):
        grand = Context(Container({'app.key': Parameter('grand_val')}))
        parent = grand.nested(Container({}))
        child = parent.nested(Container({'app.key': Parent()}))
        assert child.get('app.key') == 'grand_val'

    def test_resolves_with_parent_tree_not_child(self):
        class Conn:
            def __init__(self, dsn):
                self.dsn = dsn

        parent = Context(Container({
            'db.dsn': Parameter('parent-dsn'),
            'db.conn': Service('tests.test_references.Conn', {'dsn': Reference('db.dsn')}),
        }))
        child = parent.nested(Container({
            'db.dsn': Parameter('child-dsn'),
            'db.conn': Parent(),
        }))
        assert child.get('db.conn').dsn == 'parent-dsn'


class Conn:
    def __init__(self, dsn):
        self.dsn = dsn


class TestDecoratedContextIsolation:

    def test_decorated_resolves_with_decorated_context(self):
        """Referências internas do recurso decorado resolvem no contexto decorado."""
        inner = Context(Container({
            'db.dsn': Parameter('inner-dsn'),
            'db.conn': Service('tests.test_references.Conn', {'dsn': Reference('db.dsn')}),
        }))
        outer = Context(Container({
            'db.dsn': Parameter('outer-dsn'),
            'db.conn': Decorated(inner),
        }))
        assert outer.get('db.conn').dsn == 'inner-dsn'

    def test_decorated_ignores_caller_shadowing(self):
        inner = Context(Container({
            'db.dsn': Parameter('inner-dsn'),
            'dsn': Parameter('inner-value'),
        }))
        outer = Context(Container({
            'dsn': Parameter('outer-value'),
            'db.dsn': Decorated(inner),
        }))
        assert outer.get('db.dsn') == 'inner-dsn'

    def test_decorated_walks_decorated_hierarchy_not_callers(self):
        grand = Context(Container({'app.host': Parameter('grand-host')}))
        inner_root = grand.nested(Container({}))
        outer_root = Context(Container({'app.host': Parameter('outer-host')}))
        outer = outer_root.nested(Container({'app.host': Decorated(inner_root)}))
        assert outer.get('app.host') == 'grand-host'

    def test_decorated_missing_in_decorated_returns_none(self):
        inner = Context(Container({}))
        outer = Context(Container({'x': Decorated(inner)}))
        assert outer.get('x') is None

    def test_decorated_delegates_by_name(self):
        inner = Context(Container({'shared': Parameter('inner_val')}))
        outer = Context(Container({'shared': Decorated(inner)}))
        assert outer.get('shared') == 'inner_val'
