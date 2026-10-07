from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import parso
from parso.python.tree import Module
from parso.tree import Leaf

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    Command,
    Position,
    Range,
    TextDocumentEdit,
    TextDocumentIdentifier,
    TextEdit,
    WorkspaceEdit,
)
from ....uri import path_to_uri
from ....utils import make_default
from .execute_command_base import ExecuteCommandBase

REMOVE_VARIABLE_COMMAND = "pyserver.source.removeVariable"


@dataclass
class RemoveVariableArguments:
    file_name: Path
    text_range: Range
    target: str


def new_command(file_name: Path, text_range: Range, name: str) -> Command:
    return Command(
        f"Remove variable {name!r}",
        "",
        REMOVE_VARIABLE_COMMAND,
        [RemoveVariableArguments(file_name, text_range, name)],
    )


class ExecuteRemoveVariableMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[REMOVE_VARIABLE_COMMAND] = self.remove_variable

    def remove_variable(self, arguments: List[RemoveVariableArguments]) -> None:
        edit = self._remove_variable(arguments[0])
        self.apply(edit)

    def _remove_variable(
        self, arguments: RemoveVariableArguments
    ) -> Optional[WorkspaceEdit]:
        document = self.base_server.session.get_document(Path(arguments.file_name))
        name = arguments.target

        tree: Module = parso.parse(document.text)
        pos = Position(**arguments.text_range.end)
        jedi_post = (pos.line + 1, pos.character)
        leaf: Leaf = tree.get_leaf_for_position(jedi_post)

        stmt_node = leaf.search_ancestor("expr_stmt", "annassign")
        if not stmt_node:
            return None

        lhs = stmt_node.children[0]
        if lhs.type != "name" or lhs.value != name:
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

    def apply(self, edit: WorkspaceEdit) -> None:
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)
