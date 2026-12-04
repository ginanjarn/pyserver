from importlib import import_module
from pathlib import Path
from typing import Union

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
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

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.executeCommandProvider.commands = list(
            REGISTRY._command_map.keys()
        )

    def handle_execute_command_request(
        self, context: dict, params: ExecuteCommandParams
    ) -> Union[LSPAny, None]:
        REGISTRY.execute(self, params)
