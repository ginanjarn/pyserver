from dataclasses import dataclass
from pathlib import Path
from typing import List

import parso
from parso.tree import Leaf
from parso.python.tree import Module

from ....lsprotocol.lsprotocol import (
    Command,
    Range,
    Position,
    WorkspaceEdit,
    TextDocumentEdit,
    TextDocumentIdentifier,
    TextEdit,
    ApplyWorkspaceEditParams,
)
from ....uri import path_to_uri
from ....utils import make_default
from .execute_command_base import ExecuteCommandBase

COMMAND_NAME = "remove_indirect_assignment"


@dataclass
class RemoveIndirectAssignmentArguments:
    file_name: Path
    text_range: Range
    type_: str
    name: str


def new_command(file_name: Path, text_range: Range, type_: str, name: str) -> Command:
    title = f"Remove '{type_} {name}'"
    return Command(
        title,
        "",
        COMMAND_NAME,
        [RemoveIndirectAssignmentArguments(file_name, text_range, type_, name)],
    )


class ExecuteRemoveIndirectAssignmentMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[COMMAND_NAME] = self.remove_indirect_assignment

    def remove_indirect_assignment(
        self, arguments: List[RemoveIndirectAssignmentArguments]
    ) -> None:

        edit = self._remove_indirect_assignment(arguments[0])
        # update client
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)

    def _remove_indirect_assignment(
        self, arguments: RemoveIndirectAssignmentArguments
    ) -> WorkspaceEdit:
        document = self.base_server.session.get_document(Path(arguments.file_name))
        type_, name = arguments.type_, arguments.name

        tree: Module = parso.parse(document.text)
        pos = Position(**arguments.text_range.end)
        jedi_post = (pos.line + 1, pos.character)
        leaf: Leaf = tree.get_leaf_for_position(jedi_post)

        if leaf.type != "name" or leaf.value != name:
            return None

        ancestor = f"{type_}_stmt"
        stmt_node = leaf.search_ancestor(ancestor)
        if not stmt_node:
            return None

        start = stmt_node.start_pos
        end = stmt_node.end_pos
        new_text = ""

        document_changes = [
            TextDocumentEdit(
                TextDocumentIdentifier(path_to_uri(document.file_name)),
                edits=[
                    TextEdit(
                        Range(
                            Position(start[0] - 1, start[1]),
                            Position(end[0] - 1, end[1]),
                        ),
                        new_text,
                    )
                ],
            )
        ]

        return make_default(WorkspaceEdit, documentChanges=document_changes)
