from typing import Callable, List, Optional, Tuple

from ...lsprotocol.lsprotocol import (
    CodeAction,
    CodeActionKind,
    Command,
    Diagnostic,
    Range,
)
from ...session import Document
from ...utils import make_default


def command_to_action(c: Command, kind: CodeActionKind) -> CodeAction:
    return make_default(CodeAction, title=c.title, kind=kind, command=c)


CommandGenerator = Callable[[Document, Range, List[Diagnostic]], List[Command]]


class CodeActionRegistry:

    def __init__(self) -> None:
        self._actions: List[Tuple[CommandGenerator, CodeActionKind]] = []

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
                (func, kind)
                for (func, kind) in self._actions
                if kind.startswith(tuple(only))
            ]

        func_args = (document, text_range, diagnostics)
        items = []
        for func, kind in actions:
            commands = func(*func_args)
            code_actions = [command_to_action(c, kind) for c in commands]
            items.extend(code_actions)

        return items


REGISTRY = CodeActionRegistry()
