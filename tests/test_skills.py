from importlib.resources import files
from pathlib import Path

import pytest

from logos_cdi.application import Application
from logos_cdi.skills import SkillsModule

SKILLS_DIR = Path(__file__).resolve().parents[1] / 'src' / 'logos_cdi' / 'skills'
PACKAGED_SKILLS = files('logos_cdi') / 'skills'


@pytest.fixture
def app() -> Application:
    return Application(modules=[SkillsModule()])


class TestSkillsModule:

    def test_reads_skills_from_package_by_default(self, app):
        content = app.get('skill.logos-cdi-references')
        assert content.startswith('---')
        assert 'logos-cdi: References' in content

    def test_all_packaged_skills_are_present(self, app):
        for skill_dir in sorted(PACKAGED_SKILLS.iterdir(), key=lambda item: item.name):
            if (skill_dir / 'SKILL.md').is_file():
                assert app.has(f'skill.{skill_dir.name}')

    def test_group_collects_skills_with_self_reference(self, app):
        group = app.get('skill.group')
        assert 'logos-cdi-application' in group
        assert 'logos-cdi-references' in group
        assert group['logos-cdi-application'].startswith('---')
        assert group['group'] is group

    def test_custom_dir_is_used_when_given(self):
        app = Application(modules=[SkillsModule(SKILLS_DIR)])
        assert app.get('skill.logos-cdi-patterns').startswith('---')

    def test_missing_dir_registers_only_the_group(self):
        app = Application(modules=[SkillsModule('/caminho/que/nao/existe')])
        group = app.get('skill.group')
        assert list(group.keys()) == ['group']
        assert group['group'] is group
