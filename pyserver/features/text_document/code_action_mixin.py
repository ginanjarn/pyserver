from typing import Callable, List, Optional, Tuple, Union

from parso import parse as ast_parse
from parso.python.tree import Function

from ...base_server import BaseServer
from ...lsprotocol.lsprotocol import CodeActionKind, Diagnostic, Range, Position
from ...lsprotocol.server import CodeAction, CodeActionParams, Command
from ...session import Document
from ...uri import uri_to_path
from ...utils import make_default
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


def flatten(nested_list):
    items = []
    for item in nested_list:
        if isinstance(item, list):
            items.extend(flatten(item))
        else:
            items.append(item)
    return items


CodeActionGenerator = Callable[
    [CodeActionKind, Document, Range, List[Diagnostic]], List[CodeAction]
]


class CodeActionManager:

    def __init__(self) -> None:
        self._actions: List[Tuple[CodeActionGenerator, CodeActionKind]] = []

    def register(self, kind: CodeActionKind):
        """register function as code action generator"""

        def inner(func):
            self._actions.append((func, kind))
            return func

        return inner

    def get_code_actions(
        self,
        document: Document,
        text_range: Range,
        diagnostics: Optional[List[Diagnostic]] = None,
        only: Optional[List[CodeActionKind]] = None,
    ) -> List[CodeAction]:
        """"""

        actions = self._actions
        diagnostics = diagnostics or []
        if only:
            # filter actions
            actions = [
                (func, kind) for (func, kind) in self._actions if kind.startswith(only)
            ]

        code_actions = [
            func(kind, document, text_range, diagnostics) for (func, kind) in actions
        ]
        return flatten(code_actions)


action_manager = CodeActionManager()


def command_to_action(c: Command, kind: CodeActionKind) -> CodeAction:
    return make_default(CodeAction, title=c.title, kind=kind, command=c)


@action_manager.register(CodeActionKind.QuickFix)
def remove_unused_import(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    unused_imports = [d for d in diagnostics if d.code == "F401"]
    remove_commands = [
        remove_import.new_command(file_name, d["range"], d.data["name"])
        for d in unused_imports
    ]

    return [command_to_action(c, kind) for c in remove_commands]


@action_manager.register(CodeActionKind.QuickFix)
def remove_unused_variable(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    unused_variable = [d for d in diagnostics if d.code in {"F841", "F842"}]
    remove_commands = [
        remove_variable.new_command(file_name, d["range"], d.data["names"])
        for d in unused_variable
    ]

    return [command_to_action(c, kind) for c in remove_commands]


@action_manager.register(CodeActionKind.QuickFix)
def remove_unused_indirect_assignment(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    unused_assignment = [d for d in diagnostics if d.code == "F824"]
    remove_commands = [
        remove_indirect_assignment.new_command(
            file_name, d["range"], d.data["type"], d.data["name"]
        )
        for d in unused_assignment
    ]

    return [command_to_action(c, kind) for c in remove_commands]


@action_manager.register(CodeActionKind.SourceOrganizeImports)
def sort_source_imports(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    cmd = sort_imports.new_command(file_name)
    return [command_to_action(cmd, kind)]


@action_manager.register(CodeActionKind.RefactorInline)
def do_inline(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    cmd = refactor_inline.new_command(file_name, text_range.start)
    return [command_to_action(cmd, kind)]


@action_manager.register(CodeActionKind.RefactorExtract)
def do_extract(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    cmd1 = refactor_extract.new_command(file_name, text_range, "variable")
    cmd2 = refactor_extract.new_command(file_name, text_range, "method")
    return [command_to_action(cmd1, kind), command_to_action(cmd2, kind)]


@action_manager.register(CodeActionKind.Refactor)
def do_move(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:
    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))

    move_commands = [refactor_move.new_move_module_command(file_name)]
    if leaf and leaf.parent.type in {"classdef", "funcdef"}:
        move_commands.extend(
            [
                refactor_move.new_move_method_command(file_name, pos),
                refactor_move.new_move_global_command(file_name, pos),
            ]
        )

    return [command_to_action(c, kind) for c in move_commands]


@action_manager.register(CodeActionKind.Refactor)
def do_change_signature(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))
    if not leaf:
        return []

    func: Function = leaf.search_ancestor("funcdef")
    if not func:
        return []

    row, col = func.name.start_pos
    func_pos = Position(row - 1, col)
    arguments = [p.name.value for p in func.get_params()]
    return [
        refactor_change_signature.new_normalize_arguments_command(file_name, func_pos),
        refactor_change_signature.new_add_argument_command(
            file_name, func_pos, arguments
        ),
        refactor_change_signature.new_remove_argument_command(
            file_name, func_pos, arguments
        ),
        refactor_change_signature.new_reorder_arguments_command(
            file_name, func_pos, arguments
        ),
    ]


class DocumentCodeActionMixin(BaseServer):

    def handle_code_action_request(
        self, context: dict, params: CodeActionParams
    ) -> Union[List[Union[Command, CodeAction]], None]:

        document = self.session.get_document(uri_to_path(params.textDocument.uri))
        text_range = params.range
        diagnostics = params.context.get("diagnostics", [])
        only = params.context.get("only", [])
        return action_manager.get_code_actions(document, text_range, diagnostics, only)
