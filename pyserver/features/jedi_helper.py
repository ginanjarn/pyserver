from pathlib import Path
from typing import Iterator

from jedi import Project
from jedi.api.classes import BaseName as JediBaseName
from jedi.api.classes import Signature as JediSignature

_PROJECT_CACHE = {}


def get_project(path: Path) -> Project:
    """"""
    if path in _PROJECT_CACHE:
        return _PROJECT_CACHE[path]

    _project = Project(path)
    _PROJECT_CACHE[path] = _project
    return _project


def get_signature_strings(name: JediBaseName) -> Iterator[str]:
    """get signature strings"""
    yield from (signature_to_string(sig) for sig in name.get_signatures())


def signature_to_string(signature: JediSignature) -> str:
    """signature to string"""

    sig: str = signature.to_string().replace("\r", "")
    attr_name = signature.name
    if sig.startswith(attr_name):
        return sig

    pos = sig.find("(")
    return f"{attr_name}{sig[pos:]}"
