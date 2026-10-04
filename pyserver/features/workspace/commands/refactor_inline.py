from dataclasses import dataclass
from pathlib import Path
from typing import List

from rope.base.exceptions import RefactoringError
from rope.refactor.inline import create_inline

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    Command,
    Position,
    WorkspaceEdit,
)
from ....utils import make_default
from .execute_command_base import ExecuteCommandBase
from .rope_helper import (
    RopeChangeToRPC,
    calculate_offset,
    get_project,
    get_resource,
)

COMMAND_NAME = "refactor_inline"


@dataclass
class InlineArguments:
    file_name: Path
    pos: Position


def new_command(file_name: Path, pos: Position) -> Command:
    title = "Inline..."
    return Command(
        title,
        "",
        COMMAND_NAME,
        [InlineArguments(file_name, pos)],
    )


class ExecuteInlineMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[COMMAND_NAME] = self.make_inline

    def make_inline(self, arguments: List[InlineArguments]) -> None:
        try:
            edit = self._make_inline(arguments[0])
        except RefactoringError:
            return

        # update client
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)

    def _make_inline(self, argument: InlineArguments) -> WorkspaceEdit:

        root_path = self.base_server.session.root_path
        file_path = Path(argument.file_name)
        pos = argument.pos

        project = get_project(root_path, self.base_server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), pos)
        inline_change = create_inline(project, resource, offset).get_changes()
        return RopeChangeToRPC(inline_change).convert()
