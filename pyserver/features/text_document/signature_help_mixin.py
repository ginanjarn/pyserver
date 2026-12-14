from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Dict, Union

from jedi import Script
from jedi.api.classes import Signature

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ...lsprotocol.server import SignatureHelp, SignatureHelpParams
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from ..jedi_helper import get_project, signature_to_string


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


class SignatureHelpProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_signature(self) -> Dict[str, Any]:
        """"""
        row, col = self.params.jedi_rowcol()
        try:
            signatures = self.script.get_signatures(row, col)
        except Exception:
            signatures = []

        if not signatures:
            return None

        signature_items = [self.build_item(s) for s in signatures]
        return {
            "signatures": signature_items,
            "activeSignature": 0,
            "activeParameter": signature_items[0].get("activeParameter"),
        }

    def build_item(self, signature: Signature) -> dict:
        label = signature_to_string(signature)
        documentation = ""
        if docstring := signature.docstring(raw=True):
            documentation = f"<pre>{escape(docstring, quote=False)}</pre>\n\n"

        return {
            "label": label,
            "documentation": documentation,
            "parameters": [{"label": p.to_string()} for p in signature.params],
            "activeParameter": signature.index,
        }


class DocumentSignatureHelpMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.signatureHelpProvider = {
            "triggerCharacters": ["(", ",", "="],
            "retriggerCharacters": [],
            "workDoneProgress": False,
        }

    def handle_signature_help_request(
        self, context: dict, params: SignatureHelpParams
    ) -> Union[SignatureHelp, None]:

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
        service = SignatureHelpProvider(params)
        return service.get_signature()
