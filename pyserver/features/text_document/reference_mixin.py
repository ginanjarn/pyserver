from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, List, Union

from jedi import Script
from jedi.api.classes import Name

from ...lsprotocol.lsprotocol import (
    ClientCapabilities,
    Location,
    ReferenceParams,
    ServerCapabilities,
)
from ...uri import path_to_uri, uri_to_path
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


class DocumentReferenceProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_references(self) -> Dict[str, Any]:
        """"""
        try:
            candidates = self.script.get_references(*self.params.jedi_rowcol())
        except Exception:
            candidates = []

        if not candidates:
            return None

        return list(self._build_items(candidates))

    def _build_items(self, names: List[Name]) -> Iterator[dict]:
        for name in names:
            line = name.line
            column = name.column
            if (line is None) or (column is None):
                continue

            start = (line, column)
            end = (start[0], start[1] + len(name.name))
            yield {
                "uri": path_to_uri(name.module_path),
                "range": {
                    "start": {"line": start[0] - 1, "character": start[1]},
                    "end": {"line": end[0] - 1, "character": end[1]},
                },
            }


class DocumentReferenceMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.referencesProvider = True

    def handle_references_request(
        self, context: dict, params: ReferenceParams
    ) -> Union[List[Location], None]:

        file_name = uri_to_path(params.textDocument.uri)
        document = self.session.get_document(file_name)

        params = Params(
            self.session.root_path,
            document.file_name,
            document.text,
            params.position.line,
            params.position.character,
        )
        service = DocumentReferenceProvider(params)
        return service.get_references()
