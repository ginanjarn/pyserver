from importlib import import_module
from typing import Union

from ...base_server import BaseServer
from ...lsprotocol.server import ExecuteCommandParams, LSPAny
from . import commands
from .commands.command_registry import REGISTRY

# Load commands
for name in [n for n in dir(commands) if n[0] != "_"]:
    import_module(commands.__name__ + f".{name}")


class WorkspaceExecuteCommandMixin(BaseServer):

    def handle_execute_command_request(
        self, context: dict, params: ExecuteCommandParams
    ) -> Union[LSPAny, None]:
        REGISTRY.execute(self, params)
