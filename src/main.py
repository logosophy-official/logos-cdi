from logos_cdi.abstract import AbstractContext
from logos_cdi.application import Application, AbstractModule
from logos_cdi.container import Container
from logos_cdi.references import Reference, Group, Self
from logos_cdi.resources import Parameter, Service


class S:
    def __init__(self, ref):
        self.ref = ref


class SampleModule(AbstractModule):

    def define_context(self, context: AbstractContext) -> AbstractContext:
        return context.nested(Container({
            'parameter.foo': Parameter('foo'),
            'parameter.bar': Reference('parameter.foo'),
            'parameter.group': Group(r'parameter\.(?P<name>.*)'),
            's': Service('main.S', {
                "ref": Self()
            })
        }))


app = Application(modules=[
    SampleModule()
])


if __name__ == '__main__':
    s = app.get('s')
    s2 = app.get('s')
    print(s)