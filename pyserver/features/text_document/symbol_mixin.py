from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Union

from jedi import Script
from jedi.api.classes import Name

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities, SymbolKind
from ...lsprotocol.server import DocumentSymbol, DocumentSymbolParams, SymbolInformation
from ...uri import path_to_uri, uri_to_path
from ..base_feature import BaseFeature
from ..jedi_helper import get_project


@dataclass
class Params:
    workspace_path: Path
    file_path: Path
    text: str


class DocumentSymbolProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_symbols(self) -> Dict[str, Any]:
        """"""
        try:
            candidates = self.script.get_names()
        except Exception:
            candidates = []

        if not candidates:
            return None

        # transform as rpc
        return list(self._build_items(candidates))

    SYMBOL_KIND = {
        "module": SymbolKind.Module,
        "class": SymbolKind.Class,
        "instance": SymbolKind.Variable,
        "function": SymbolKind.Function,
        "param": SymbolKind.Variable,
        "path": SymbolKind.File,
        "keyword": SymbolKind.Key,
        "property": SymbolKind.Property,
        "statement": SymbolKind.Variable,
    }

    def _build_items(
        self, names: List[Name], container: Optional[str] = None
    ) -> Iterator[dict]:
        for name in names:
            symbol_path = name.module_path
            symbol_name = name.name
            symbol_type = name.type
            symbol_start = name.line, name.column
            symbol_end = name.line, name.column + len(symbol_name)

            yield {
                "name": symbol_name,
                "kind": self.SYMBOL_KIND[symbol_type],
                "containerName": container,
                "location": {
                    "uri": path_to_uri(symbol_path),
                    "range": {
                        "start": {
                            "line": symbol_start[0] - 1,
                            "character": symbol_start[1],
                        },
                        "end": {
                            "line": symbol_end[0] - 1,
                            "character": symbol_end[1],
                        },
                    },
                },
            }

            # get symbol defined in a class
            if name.get_line_code().strip().startswith("class"):
                yield from self._build_items(name.defined_names(), symbol_name)


class DocumentSymbolMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.documentSymbolProvider = True

    def handle_document_symbol_request(
        self, context: dict, params: DocumentSymbolParams
    ) -> Union[List[SymbolInformation], List[DocumentSymbol], None]:

        file_name = uri_to_path(params.textDocument.uri)
        document = self.session.get_document(file_name)

        params = Params(
            self.session.root_path,
            document.file_name,
            document.text,
        )
        service = DocumentSymbolProvider(params)
        return service.get_symbols()
