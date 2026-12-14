import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from jedi import Script
from jedi.api.classes import Completion
from parso.tree import Leaf

from ...lsprotocol.lsprotocol import (
    ClientCapabilities,
    CompletionItemKind,
    ServerCapabilities,
)
from ...lsprotocol.server import CompletionItem, CompletionList, CompletionParams
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from ..jedi_helper import get_project, get_signature_strings


@dataclass
class Params:
    project_path: Path
    file_path: Path
    text: str
    line: int
    character: int

    def jedi_rowcol(self):
        # jedi use one based line index
        return self.line + 1, self.character


IDENTIFIER_TYPE = "name"
KEYWORD_TYPE = "keyword"
CALLABLE_TYPES = frozenset({"class", "function"})
LITERAL_TYPES = frozenset({"string", "fstring_string", "number"})
ENDMARKER_TYPES = frozenset({"endmarker", "newline"})
CLOSING_PUNCTUATIONS = frozenset({":", ")", "]", "}"})
# 1st element of sys.path is working directory
LIBRARY_PATH = tuple(sys.path[1:])


class ResultItem:
    __slots__ = ("text", "signature", "kind", "_has_params", "_is_override")

    def __init__(self, text: str, signature: str, kind: str):
        self.text = text
        self.signature = signature
        self.kind = kind
        self._has_params = signature.find("()") == -1
        self._is_override = self.signature.find("(self") > -1

    def insert_text(
        self, append_bracket: bool = False, maybe_override: bool = False
    ) -> str:
        if self.kind != "function":
            return self.text
        if not append_bracket:
            return self.text
        if maybe_override and self._is_override:
            return f"{self.signature}:"
        if self._has_params:
            return f"{self.text}(${{1}})"
        return f"{self.text}()"


class CompletionProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.project_path),
        )
        self.text_edit_range = {}
        self.is_append_bracket = False
        self.maybe_override = False

    def get_completions(self) -> Optional[Dict[str, Any]]:
        """"""
        jedi_rowcol = self.params.jedi_rowcol()
        cursor_leaf = self.script._module_node.get_leaf_for_position(jedi_rowcol)
        if not self._is_return_completion(cursor_leaf):
            return None

        try:
            completion_items = self.script.complete(*jedi_rowcol)
        except Exception:
            completion_items = []

        if not completion_items:
            return None

        self.text_edit_range = self._get_replaced_text_range(jedi_rowcol, cursor_leaf)
        self.is_append_bracket = self._check_is_append_bracket(
            self.script._code_lines[self.params.line],  # Text line at cursor location
            cursor_leaf,
        )
        self.maybe_override = self._check_maybe_override(cursor_leaf)

        # transform as rpc
        return {
            "isIncomplete": True,
            "itemDefaults": {
                "editRange": {
                    "start": {"line": 0, "character": 0},
                    "end": {"line": 0, "character": 0},
                }
            },
            "items": [self._build_item(completion) for completion in completion_items],
        }

    @staticmethod
    def _is_return_completion(leaf: Optional[Leaf]) -> bool:
        """check if return completion
        For example if leaf is literal or number, completion is unavailable.
        """

        if not leaf:
            return True

        leaf_type = leaf.type
        if leaf_type == IDENTIFIER_TYPE:
            return True

        if leaf_type in LITERAL_TYPES:
            return False

        prev = leaf.get_previous_leaf()

        # after keyword e.g. 'import <cursor>'
        if prev and prev.type == KEYWORD_TYPE:
            return True

        if leaf_type in ENDMARKER_TYPES:
            if not prev:
                return False

            # after closing operator e.g. 'def fn()<cursor>'
            if prev.value in CLOSING_PUNCTUATIONS:
                return False
            return True

        if leaf.value in CLOSING_PUNCTUATIONS:
            return False
        return True

    def _check_is_append_bracket(self, cursor_line: str, leaf: Optional[Leaf]) -> bool:
        if not leaf:
            return False

        if leaf.value == "(":
            return False

        # followed by open bracket e.g. 'print<cursor> ('
        if (next_leaf := leaf.get_next_leaf()) and next_leaf.value == "(":
            return False
        # import statement
        if (parent := leaf.parent) and parent.type.startswith("import"):
            return False

        if (line := cursor_line.lstrip()) and line.startswith(
            (
                "@",  # decorator
                "import ",  # import
                "from ",  # from .. import
            )
        ):
            return False

        return True

    def _check_maybe_override(self, leaf: Optional[Leaf]) -> bool:
        if not leaf:
            return False
        if (prev := leaf.get_previous_leaf()) and prev.value == "def":
            return True
        return False

    def _get_replaced_text_range(
        self, cursor_location: tuple, leaf: Optional[Leaf]
    ) -> dict:
        """get replaced text range"""

        if leaf and leaf.type == IDENTIFIER_TYPE:
            start = leaf.start_pos
            end = leaf.end_pos
        else:
            start = end = cursor_location

        # jedi use 1-based line index
        return {
            "start": {"line": start[0] - 1, "character": start[1]},
            "end": {"line": end[0] - 1, "character": end[1]},
        }

    kind_map = defaultdict(
        lambda: CompletionItemKind.Text,  # default 'text'
        {
            "module": CompletionItemKind.Module,
            "class": CompletionItemKind.Class,
            "instance": CompletionItemKind.Reference,
            "function": CompletionItemKind.Function,
            "param": CompletionItemKind.TypeParameter,
            "path": CompletionItemKind.File,
            "keyword": CompletionItemKind.Keyword,
            "property": CompletionItemKind.Property,
            "statement": CompletionItemKind.Variable,
        },
    )

    cached_items = dict()

    def get_completion_item(self, completion: Completion) -> ResultItem:
        text = completion.name
        kind = completion.type
        signature = ""

        # only get signatures for class and function
        if kind in CALLABLE_TYPES:
            try:
                signatures = get_signature_strings(completion)
                signature = next(signatures)
            except Exception:
                pass

        return ResultItem(text, signature, kind)

    def _build_item(self, completion: Completion) -> dict:
        name = completion.name
        module_path = str(completion.module_path)
        cache_key = (module_path, name)

        if _item := self.cached_items.get(cache_key):
            item = _item
        elif module_path.startswith(LIBRARY_PATH):
            # store library item into cache
            item = self.get_completion_item(completion)
            # store
            if item.kind in CALLABLE_TYPES:
                self.cached_items[cache_key] = item
        else:
            item = self.get_completion_item(completion)

        insert_text = item.insert_text(self.is_append_bracket, self.maybe_override)
        return {
            "label": item.text,
            "labelDetails": {},
            "kind": self.kind_map[item.kind],
            "preselect": False,
            "sortText": item.text,
            "filterText": item.text,
            "detail": item.signature,
            "insertTextFormat": 2,  # insert format = snippet
            "textEdit": {
                "range": self.text_edit_range,
                "newText": insert_text,
            },
        }


class DocumentCompletionMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.completionProvider = {
            "triggerCharacters": ["[", "{", "(", ",", "."],
            "allCommitCharacters": [],
            "resolveProvider": False,
            "completionItem": {"labelDetailsSupport": False},
            "workDoneProgress": False,
        }

    def handle_completion_request(
        self, context: dict, params: CompletionParams
    ) -> Union[List[CompletionItem], CompletionList, None]:

        file_name = uri_to_path(params.textDocument.uri)
        line = params.position.line
        character = params.position.character
        document = self.session.get_document(file_name)

        params = Params(
            self.session.root_path,
            document.file_name,
            document.text,
            line,
            character,
        )
        service = CompletionProvider(params)
        return service.get_completions()
