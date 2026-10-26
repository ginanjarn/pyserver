from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List

from parso import parse as ast_parse
from rope.refactor.inline import create_inline

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    CodeActionKind,
    Command,
    Diagnostic,
    Position,
    Range,
)
from ....session import Document
from ....utils import make_default
from ...rope_helper import calculate_offset, changeset_to_rpc, get_project, get_resource
from ...text_document.code_action_registry import REGISTRY as CODE_ACTION_REGISTRY
from .command_registry import REGISTRY, CommandExecutor

INLINE_COMMAND = "pyserver.refactor.inline"


@dataclass
class InlineArguments:
    file_name: Path
    pos: Position


def inline_command(file_name: Path, pos: Position, name: str) -> Command:
    return Command(
        f"Inline {name!r}",
        "",
        INLINE_COMMAND,
        [InlineArguments(file_name, pos)],
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.RefactorInline)
def do_inline(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))
    if not leaf:
        return

    if leaf.type == "name":
        yield inline_command(file_name, pos, leaf.value)


@REGISTRY.register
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
