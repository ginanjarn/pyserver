from dataclasses import dataclass
from pathlib import Path
from typing import List

import parso
from parso.python.tree import ImportFrom, ImportName, Module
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

REMOVE_IMPORT_COMMAND = "pyserver.organizeImports.remove"


@dataclass
class RemoveImportArguments:
    file_name: Path
    text_range: Range
    name: str


def new_command(file_name: Path, text_range: Range, name: str) -> Command:
    return Command(
        f"Remove imported name {name!r}",
        "",
        REMOVE_IMPORT_COMMAND,
        [RemoveImportArguments(file_name, text_range, name)],
    )


class ExecuteRemoveImportMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[REMOVE_IMPORT_COMMAND] = self.remove_import

    def remove_import(self, arguments: List[RemoveImportArguments]) -> None:
        edit = self._remove_import(arguments[0])
        self.apply(edit)

    def _remove_import(self, argument: RemoveImportArguments) -> WorkspaceEdit:

        document = self.base_server.session.get_document(Path(argument.file_name))
        remove_target = argument.name

        tree: Module = parso.parse(document.text)
        pos = Position(**argument.text_range.end)
        jedi_post = (pos.line + 1, pos.character)
        leaf: Leaf = tree.get_leaf_for_position(jedi_post)

        import_node = leaf.search_ancestor("import_from", "import_name")
        if not import_node:
            return None

        start = import_node.start_pos
        end = import_node.end_pos

        if isinstance(import_node, ImportName):
            new_text = self._get_removed_import_name(import_node, remove_target)
        elif isinstance(import_node, ImportFrom):
            new_text = self._get_removed_import_from(import_node, remove_target)
        else:
            new_text = None

        if new_text is None:
            return None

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

    @staticmethod
    def _get_removed_import_name(node: ImportName, remove_target: str):
        import_names = node.children[1]
        *_, name_alias = remove_target.split()

        # single import
        if import_names.type == "name":
            if import_names.value == name_alias:
                return ""

        names_children = import_names.children
        # single import with alias
        if import_names.type == "dotted_as_name":
            if names_children[2].value == name_alias:
                return ""

        # multiple import
        if import_names.type == "dotted_as_names":
            index = -1
            for idx, tok_or_node in enumerate(names_children):
                # name with alias
                if tok_or_node.type == "dotted_as_name":
                    if tok_or_node.children[2].value == name_alias:
                        index = idx
                        break

                if tok_or_node.value == name_alias:
                    index = idx
                    break

            if index < 0:
                return None

            if index == 0:
                import_names.children = names_children[2:]
            else:
                import_names.children = (
                    names_children[: index - 1] + names_children[index + 1 :]
                )
            return node.get_code().strip("\r\n")

        return None

    @staticmethod
    def _get_removed_import_from(node: ImportFrom, remove_target: str):
        *_, _name_alias = remove_target.split(".")
        *_, name_alias = _name_alias.split()

        # calculate 'import' keyword index
        names_index = -1
        for idx, tok in enumerate(node.children):
            if tok.type == "keyword":
                if tok.value == "import":
                    # names index is next to 'import' keyword
                    names_index = idx + 1
                    break

        if names_index < 0:
            return None

        maybe_import_names = node.children[names_index]
        # sometime import names start with '('
        if maybe_import_names.type == "operator":
            if maybe_import_names.value == "(":
                names_index += 1
                maybe_import_names = node.children[names_index]

        import_names = maybe_import_names

        # single import
        if import_names.type == "name":
            if import_names.value == name_alias:
                return ""

        names_children = import_names.children
        # single import with alias
        if import_names.type == "import_as_name":
            if names_children[2].value == name_alias:
                return ""

        # multiple import
        if import_names.type == "import_as_names":
            index = -1
            for idx, tok_or_node in enumerate(names_children):
                # name with alias
                if tok_or_node.type == "import_as_name":
                    if tok_or_node.children[2].value == name_alias:
                        index = idx
                        break

                if tok_or_node.value == name_alias:
                    index = idx
                    break

            if index < 0:
                return None

            if index == 0:
                import_names.children = names_children[2:]
            else:
                import_names.children = (
                    names_children[: index - 1] + names_children[index + 1 :]
                )
            return node.get_code().strip("\r\n")

        return None

    def apply(self, edit: WorkspaceEdit) -> None:
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)
