from dataclasses import dataclass
from html import escape
from io import StringIO
from pathlib import Path
from typing import Any, Dict, Union

from jedi import Script
from jedi.api.classes import Name
from parso.tree import Leaf

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ...lsprotocol.server import Hover, HoverParams
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from ..jedi_helper import get_project


@dataclass
class Params:
    workspace_path: Path
    file_path: Path
    text: str
    line: int
    character: int

    def jedi_rowcol(self):
        # jedi use one based line index
        return self.line + 1, self.character


class HoverProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_documentation(self) -> Dict[str, Any]:
        """"""

        leaf = self.script._module_node.get_leaf_for_position(self.params.jedi_rowcol())
        # only show documentation for keyword and identifier
        if (not leaf) or leaf.type not in {"keyword", "name"}:
            return None

        row, col = self.params.jedi_rowcol()
        try:
            help_names = self.script.help(row, col)
        except Exception:
            help_names = []

        if not help_names:
            return None

        # transform as rpc
        name_object = help_names[0]

        return {
            "contents": {
                "kind": "markdown",
                "value": self.build_content(name_object),
            },
            "range": self._get_range(leaf),
        }

    @staticmethod
    def _get_range(leaf: Leaf) -> Dict[str, Any]:
        start, end = leaf.start_pos, leaf.end_pos
        return {
            "start": {"line": start[0] - 1, "character": start[1]},
            "end": {"line": end[0] - 1, "character": end[1]},
        }

    def build_content(self, name: Name) -> str:
        buffer = StringIO()
        buffer.write(f"### {name.type} `{name.name}`\n\n")

        if name.type != "module" and name.module_name != "__main__":
            buffer.write(f"module: `{name.module_name}`\n\n")

        if name.type in {"class", "function"}:
            try:
                signatures = name.get_signatures()
                signatures = [s.to_string().replace("\r", "") for s in signatures]
            except Exception:
                signatures = []

            if signatures:
                signatures = "\n".join(signatures)
                buffer.write(f"```python\n{signatures}\n```\n\n")

        if docstring := name._get_docstring():
            buffer.write(f"<pre>{escape(docstring, quote=False)}</pre>\n\n")

        return buffer.getvalue()


class DocumentHoverMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.hoverProvider = True

    def handle_hover_request(
        self, context: dict, params: HoverParams
    ) -> Union[Hover, None]:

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
        service = HoverProvider(params)
        return service.get_documentation()
