from dataclasses import dataclass
from pathlib import Path
from typing import List

from isort.api import sort_code_string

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
from ....udiff import parse
from ....uri import path_to_uri
from ....utils import make_default
from .execute_command_base import ExecuteCommandBase

SORT_IMPORT_COMMAND = "pyserver.source.organizeImports.sort"


@dataclass
class SortImportsArguments:
    file_name: Path


def new_command(file_name: Path) -> Command:
    return Command(
        "Sort imports",
        "",
        SORT_IMPORT_COMMAND,
        [SortImportsArguments(file_name)],
    )


class ExecuteSortImportsMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[SORT_IMPORT_COMMAND] = self.sort_imports

    def sort_imports(self, arguments: List[SortImportsArguments]) -> None:
        edit = self._sort_imports(arguments[0])
        self.apply(edit)

    def _sort_imports(self, arguments: SortImportsArguments) -> WorkspaceEdit:
        document = self.base_server.session.get_document(Path(arguments.file_name))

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

        return make_default(WorkspaceEdit, documentChanges=document_changes)

    def apply(self, edit: WorkspaceEdit) -> None:
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)
