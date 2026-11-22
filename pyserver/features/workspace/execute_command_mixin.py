from importlib import import_module
from pathlib import Path
from typing import Union

from ...lsprotocol.server import ExecuteCommandParams, LSPAny
from ..base_feature import BaseFeature
from . import commands
from .commands.command_registry import REGISTRY

# Load commands
commands_path = Path(commands.__path__[0])
for path in commands_path.glob("*.py"):
    modname = path.stem
    if modname[0] == "_":
        continue
    import_module(commands.__name__ + f".{modname}")


class WorkspaceExecuteCommandMixin(BaseFeature):

    def handle_execute_command_request(
        self, context: dict, params: ExecuteCommandParams
    ) -> Union[LSPAny, None]:
        REGISTRY.execute(self, params)
