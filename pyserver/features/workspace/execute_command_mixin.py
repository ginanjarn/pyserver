from typing import Union

from ...base_server import BaseServer
from ...lsprotocol.server import ExecuteCommandParams, LSPAny
from .commands.command_registry import registry


class WorkspaceExecuteCommandMixin(BaseServer):

    def handle_execute_command_request(
        self, context: dict, params: ExecuteCommandParams
    ) -> Union[LSPAny, None]:
        registry.execute(self, params)
