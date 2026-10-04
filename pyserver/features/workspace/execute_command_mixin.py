from typing import Union

from ...base_server import BaseServer
from ...lsprotocol.server import ExecuteCommandParams, LSPAny
from .commands.refactor_extract import ExecuteExtractMixin
from .commands.refactor_inline import ExecuteInlineMixin
from .commands.remove_import import ExecuteRemoveImportMixin
from .commands.remove_indirect_assignment import ExecuteRemoveIndirectAssignmentMixin
from .commands.remove_variable import ExecuteRemoveVariableMixin
from .commands.sort_imports import ExecuteSortImportsMixin


class CommandExecutor(
    ExecuteRemoveImportMixin,
    ExecuteRemoveIndirectAssignmentMixin,
    ExecuteRemoveVariableMixin,
    ExecuteSortImportsMixin,
    ExecuteInlineMixin,
    ExecuteExtractMixin,
):
    """"""


class WorkspaceExecuteCommandMixin(BaseServer):

    def handle_execute_command_request(
        self, context: dict, params: ExecuteCommandParams
    ) -> Union[LSPAny, None]:
        executor = CommandExecutor(self)
        executor.execute(params)
