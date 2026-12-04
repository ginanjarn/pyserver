from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, List, Union

from jedi import Script
from jedi.api.classes import Name

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities, SymbolKind
from ...lsprotocol.server import DocumentSymbol, DocumentSymbolParams, SymbolInformation
from ...uri import uri_to_path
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

    def _build_items(self, names: List[Name]) -> Iterator[dict]:
        for name in names:
            name_str = name.name
            name_type = name.type
            start = name.line, name.column
            end = name.line, name.column + len(name_str)

            yield {
                "name": name_str,
                "kind": self.SYMBOL_KIND[name_type],
                "range": {
                    "start": {"line": start[0] - 1, "character": start[1]},
                    "end": {"line": end[0] - 1, "character": end[1]},
                },
            }

            # get symbol defined in a class
            if not name.get_line_code().strip().startswith("class"):
                continue

            for subname in name.defined_names():
                sn_str = subname.name
                sn_type = subname.type
                sn_start = subname.line, subname.column
                sn_end = subname.line, subname.column + len(sn_str)

                yield {
                    "name": f"{name_str}.{sn_str}",
                    "kind": self.SYMBOL_KIND[sn_type],
                    "range": {
                        "start": {"line": sn_start[0] - 1, "character": sn_start[1]},
                        "end": {"line": sn_end[0] - 1, "character": sn_end[1]},
                    },
                }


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
