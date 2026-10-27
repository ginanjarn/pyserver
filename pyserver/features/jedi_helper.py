from pathlib import Path
from jedi import Project

_PROJECT_CACHE = {}


def get_project(path: Path) -> Project:
    """"""
    if path in _PROJECT_CACHE:
        return _PROJECT_CACHE[path]

    _project = Project(path)
    _PROJECT_CACHE[path] = _project
    return _project
