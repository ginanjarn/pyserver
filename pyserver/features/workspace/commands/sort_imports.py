from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List

from isort.api import sort_code_string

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
from ....udiff import parse
from ....uri import path_to_uri
from ....utils import make_default
from ...text_document.code_action_registry import REGISTRY as CODE_ACTION_REGISTRY
from .command_registry import REGISTRY, CommandExecutor

SORT_IMPORT_COMMAND = "pyserver.source.organizeImports.sort"


@dataclass
class SortImportsArguments:
    file_name: Path


def sort_import_command(file_name: Path) -> Command:
    return Command(
        "Sort imports",
        "",
        SORT_IMPORT_COMMAND,
        [SortImportsArguments(file_name)],
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.SourceOrganizeImports)
def sort_source_imports(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    yield sort_import_command(file_name)


@REGISTRY.register
class SortImports(CommandExecutor):
    command = SORT_IMPORT_COMMAND

    def execute(self):
        argument = self.params.arguments[0]
        document = self.server.session.get_document(Path(argument.file_name))

        sorted_diff = sort_code_string(document.text, show_diff=True, profile="black")
        diff = parse(sorted_diff)

        edits = []
        for hunk in diff.hunks:
            start_line = hunk.rm_start - 1
            start_offset = 0
            end_line = hunk.rm_end - 1
            end_offset = len(hunk.removed_lines[-1])
            new_text = hunk.new_text

            edit = TextEdit(
                Range(
                    Position(start_line, start_offset),
                    Position(end_line, end_offset),
                ),
                new_text,
            )
            edits.append(edit)

        document_changes = [
            TextDocumentEdit(
                TextDocumentIdentifier(path_to_uri(document.file_name)), edits=edits
            )
        ]

        edit = make_default(WorkspaceEdit, documentChanges=document_changes)
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
