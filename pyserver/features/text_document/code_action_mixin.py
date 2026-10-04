from typing import Any, Callable, List, Optional, Union

from ...base_server import BaseServer
from ...lsprotocol.lsprotocol import CodeActionKind, Diagnostic, Range
from ...lsprotocol.server import CodeAction, CodeActionParams, Command
from ...session import Document
from ...uri import uri_to_path
from ...utils import make_default
from ..workspace.commands import (
    remove_import,
    remove_indirect_assignment,
    remove_variable,
    sort_imports,
    refactor_inline,
    refactor_extract,
)

ACTIONS: List[str, Callable[[...], Any]] = []


def register_action_kind(kind: CodeActionKind):
    """"""

    def inner(func):
        ACTIONS.append((kind, func))
        return func

    return inner


def flatten(nested_list):
    items = []
    for item in nested_list:
        if isinstance(item, list):
            items.extend(flatten(item))
        else:
            items.append(item)
    return items


def get_code_actions(
    document: Document,
    text_range: Range,
    diagnostics: Optional[List[Diagnostic]] = None,
    only: Optional[List[CodeActionKind]] = None,
) -> List[CodeAction]:
    """"""

    actions = ACTIONS
    diagnostics = diagnostics or []
    if only:
        # filter actions
        actions = [(kind, func) for (kind, func) in ACTIONS if kind.startswith(only)]

    code_actions = [
        func(kind, document, text_range, diagnostics) for (kind, func) in actions
    ]
    return flatten(code_actions)


@register_action_kind(CodeActionKind.SourceOrganizeImports)
def remove_unused_import(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    unused_imports = [d for d in diagnostics if d.code == "F401"]
    remove_commands = [
        remove_import.new_command(file_name, d["range"], d.data["name"])
        for d in unused_imports
    ]

    return [
        make_default(CodeAction, title=c.title, kind=kind, command=c)
        for c in remove_commands
    ]


@register_action_kind(CodeActionKind.Source)
def remove_unused_variable(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    unused_variable = [d for d in diagnostics if d.code in {"F841", "F842"}]
    remove_commands = [
        remove_variable.new_command(file_name, d["range"], d.data["names"])
        for d in unused_variable
    ]

    return [
        make_default(CodeAction, title=c.title, kind=kind, command=c)
        for c in remove_commands
    ]


@register_action_kind(CodeActionKind.Source)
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

    return [
        make_default(CodeAction, title=c.title, kind=kind, command=c)
        for c in remove_commands
    ]


@register_action_kind(CodeActionKind.Source)
def sort_source_imports(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    cmd = sort_imports.new_command(file_name)
    return make_default(CodeAction, title=cmd.title, kind=kind, command=cmd)


@register_action_kind(CodeActionKind.RefactorInline)
def do_inline(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    cmd = refactor_inline.new_command(file_name, text_range.start)
    return make_default(CodeAction, title=cmd.title, kind=kind, command=cmd)


@register_action_kind(CodeActionKind.RefactorExtract)
def do_extract(
    kind, document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> List[CodeAction]:

    file_name = document.file_name
    target = "variable" if text_range.start.line == text_range.end.line else "method"
    cmd = refactor_extract.new_command(file_name, text_range, target)
    return make_default(CodeAction, title=cmd.title, kind=kind, command=cmd)


class DocumentCodeActionMixin(BaseServer):

    def handle_code_action_request(
        self, context: dict, params: CodeActionParams
    ) -> Union[List[Union[Command, CodeAction]], None]:

        document = self.session.get_document(uri_to_path(params.textDocument.uri))
        text_range = params.range
        diagnostics = params.context.get("diagnostics", [])
        only = params.context.get("only", [])
        return get_code_actions(document, text_range, diagnostics, only)
