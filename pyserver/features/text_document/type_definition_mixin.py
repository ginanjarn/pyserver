from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from jedi import Script
from jedi.api.classes import Name

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ...lsprotocol.server import Definition, DefinitionLink, TypeDefinitionParams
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


class TypeDefinitionProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_definition(self) -> Optional[List[Dict[str, Any]]]:
        """"""
        leaf = self.script._module_node.get_leaf_for_position(self.params.jedi_rowcol())

        # only show definition for identifier
        if (not leaf) or leaf.type != "name":
            return None

        jedi_rowcol = self.params.jedi_rowcol()
        definitions = self.script.infer(*jedi_rowcol, follow_imports=True)

        if not definitions:
            return None

        # transform as rpc
        return list(self.build_items(definitions))

    def build_items(self, names: List[Name]):
        # jedi rows start with 1, columns start with 0
        default = (1, 0)

        for name in names:
            try:
                path = name.module_path
                start = name.get_definition_start_position() or default
                end = name.get_definition_end_position() or default
            except Exception:
                continue

            # may be path unknown
            if not path:
                continue

            yield {
                "uri": path_to_uri(str(path)),
                "range": {
                    "start": {"line": start[0] - 1, "character": start[1]},
                    "end": {"line": end[0] - 1, "character": end[1]},
                },
            }


class DocumentTypeDefinitionMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.typeDefinitionProvider = True

    def handle_type_definition_request(
        self, context: dict, params: TypeDefinitionParams
    ) -> Union[Definition, List[DefinitionLink], None]:

        file_name = uri_to_path(params.textDocument.uri)
        document = self.session.get_document(file_name)
        line = params.position.line
        character = params.position.character

        params = Params(
            self.session.root_path,
            document.file_name,
            document.text,
            line,
            character,
        )
        service = TypeDefinitionProvider(params)
        return service.get_definition()
