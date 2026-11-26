from __future__ import annotations
from importlib.resources import files
from pathlib import Path
from typing import Optional, Union
from logos_cdi.abstract import AbstractContext
from logos_cdi.application import AbstractModule
from logos_cdi.container import Container
from logos_cdi.references import Group
from logos_cdi.resources import Parameter


class SkillsModule(AbstractModule):
    """Registra cada skill empacotada em `logos_cdi/skills/<slug>/SKILL.md` como recurso `skill.<slug>`."""

    def __init__(self, skills_dir: Optional[Union[str, Path]] = None) -> None:
        super().__init__()
        self._skills_dir = Path(skills_dir) if skills_dir is not None else None

    def _skills_root(self):
        if self._skills_dir is not None:
            return self._skills_dir
        return files('logos_cdi') / 'skills'

    def define_context(self, context: AbstractContext) -> AbstractContext:
        resources = {
            'skill.group': Group(r'skill\.(?P<name>.*)'),
        }
        root = self._skills_root()
        if root.is_dir():
            for skill_dir in sorted(root.iterdir(), key=lambda item: item.name):
                skill_file = skill_dir / 'SKILL.md'
                if skill_file.is_file():
                    resources[f'skill.{skill_dir.name}'] = Parameter(skill_file.read_text(encoding='utf-8'))
        return context.nested(Container(resources))
