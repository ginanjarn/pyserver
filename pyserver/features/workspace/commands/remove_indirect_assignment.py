from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List

import parso
from parso.python.tree import Module
from parso.tree import Leaf

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    CodeActionKind,
    Command,
    Diagnostic,
    Position,
    Range,
    TextDocumentEdit,
    TextDocumentIdentifier,
    TextEdit,
    WorkspaceEdit,
)
from ....session import Document
from ....uri import path_to_uri
from ....utils import make_default
from ...text_document.code_action_registry import REGISTRY as CODE_ACTION_REGISTRY
from .command_registry import REGISTRY, CommandExecutor

REMOVE_INDIRECT_COMMAND = "pyserver.source.removeIndirectAssignment"


@dataclass
class RemoveIndirectAssignmentArguments:
    file_name: Path
    text_range: Range
    type_: str
    name: str


def remove_indirect_assignment_command(
    file_name: Path, text_range: Range, type_: str, name: str
) -> Command:
    return Command(
        f"Remove '{type_} {name}'",
        "",
        REMOVE_INDIRECT_COMMAND,
        [RemoveIndirectAssignmentArguments(file_name, text_range, type_, name)],
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.QuickFix)
def remove_unused_indirect_assignment(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    unused_assignment = [d for d in diagnostics if d.code == "F824"]
    yield from (
        remove_indirect_assignment_command(
            file_name, d["range"], d.data["type"], d.data["name"]
        )
        for d in unused_assignment
    )


@REGISTRY.register
class RemoveIndirectAssignment(CommandExecutor):
    command = REMOVE_INDIRECT_COMMAND

    def execute(self):
        argument = self.params.arguments[0]
        document = self.server.session.get_document(Path(argument.file_name))
        type_, name = argument.type_, argument.name

        tree: Module = parso.parse(document.text)
        pos = Position(**argument.text_range.end)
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

        edit = make_default(WorkspaceEdit, documentChanges=document_changes)
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
