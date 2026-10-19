from dataclasses import dataclass
from pathlib import Path

from rope.refactor.inline import create_inline

from ....lsprotocol.lsprotocol import ApplyWorkspaceEditParams, Command, Position
from ....utils import make_default
from ...rope_helper import calculate_offset, changeset_to_rpc, get_project, get_resource
from .command_registry import CommandExecutor, registry

INLINE_COMMAND = "pyserver.refactor.inline"


@dataclass
class InlineArguments:
    file_name: Path
    pos: Position


def inline_command(file_name: Path, pos: Position) -> Command:
    return Command(
        "Inline...",
        "",
        INLINE_COMMAND,
        [InlineArguments(file_name, pos)],
    )


@registry.register
class RefactorInline(CommandExecutor):
    command = INLINE_COMMAND

    def execute(self):
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)
        pos = argument.pos

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), pos)
        inlined_change = create_inline(project, resource, offset).get_changes()
        edit = changeset_to_rpc(inlined_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
