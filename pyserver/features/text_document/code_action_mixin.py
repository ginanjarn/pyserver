from typing import Iterator, List, Union

from parso import parse as ast_parse
from parso.python.tree import Function

from ...base_server import BaseServer
from ...lsprotocol.lsprotocol import CodeActionKind, Diagnostic, Position, Range
from ...lsprotocol.server import CodeAction, CodeActionParams, Command
from ...session import Document
from ...uri import uri_to_path
from ..workspace.commands import (
    refactor_change_signature,
    refactor_extract,
    refactor_inline,
    refactor_move,
    remove_import,
    remove_indirect_assignment,
    remove_variable,
    sort_imports,
)
from .code_action_registry import REGISTRY as CODE_ACTION_REGISTRY


@CODE_ACTION_REGISTRY.register(CodeActionKind.QuickFix)
def remove_unused_import(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    unused_imports = [d for d in diagnostics if d.code == "F401"]
    yield from (
        remove_import.remove_import_command(file_name, d["range"], d.data["name"])
        for d in unused_imports
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.QuickFix)
def remove_unused_variable(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    unused_variable = [d for d in diagnostics if d.code in {"F841", "F842"}]
    yield from (
        remove_variable.new_command(file_name, d["range"], d.data["names"])
        for d in unused_variable
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.QuickFix)
def remove_unused_indirect_assignment(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    unused_assignment = [d for d in diagnostics if d.code == "F824"]
    yield from (
        remove_indirect_assignment.remove_indirect_assignment_command(
            file_name, d["range"], d.data["type"], d.data["name"]
        )
        for d in unused_assignment
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.SourceOrganizeImports)
def sort_source_imports(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    yield sort_imports.sort_import_command(file_name)


@CODE_ACTION_REGISTRY.register(CodeActionKind.RefactorInline)
def do_inline(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    yield refactor_inline.inline_command(file_name, text_range.start)


@CODE_ACTION_REGISTRY.register(CodeActionKind.RefactorExtract)
def do_extract(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    yield from (
        refactor_extract.extract_variable_command(file_name, text_range),
        refactor_extract.extract_method_command(file_name, text_range),
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.Refactor)
def do_move(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:
    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))

    yield refactor_move.move_module_command(file_name)

    if leaf:
        if node := leaf.search_ancestor("funcdef", "classdef"):
            if node.parent.type == "file_input":
                yield refactor_move.move_global_command(file_name, pos)

            parent = node.parent
            if parent.type == "suite":
                parent = parent.parent
            if node.type == "funcdef" and parent.type == "classdef":
                yield refactor_move.move_method_command(file_name, pos)


@CODE_ACTION_REGISTRY.register(CodeActionKind.Refactor)
def do_change_signature(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))
    if not leaf:
        return []

    parent = leaf.parent
    if parent.type != "funcdef":
        return []

    func: Function = parent
    row, col = func.name.start_pos
    func_pos = Position(row - 1, col)
    arguments = [p.name.value for p in func.get_params()]

    yield from (
        refactor_change_signature.normalize_arguments_command(file_name, func_pos),
        refactor_change_signature.add_argument_command(file_name, func_pos, arguments),
        refactor_change_signature.remove_argument_command(
            file_name, func_pos, arguments
        ),
        refactor_change_signature.reorder_arguments_command(
            file_name, func_pos, arguments
        ),
    )


class DocumentCodeActionMixin(BaseServer):

    def handle_code_action_request(
        self, context: dict, params: CodeActionParams
    ) -> Union[List[Union[Command, CodeAction]], None]:

        document = self.session.get_document(uri_to_path(params.textDocument.uri))
        text_range = params.range
        diagnostics = params.context.get("diagnostics", [])
        only = params.context.get("only", [])
        return CODE_ACTION_REGISTRY.get_code_actions(
            document, text_range, diagnostics, only
        )
