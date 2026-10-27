from dataclasses import dataclass
from html import escape
from pathlib import Path
from textwrap import indent
from typing import Any, Dict, List, Union

from jedi import Script
from jedi.api.classes import Signature

from ...base_server import BaseServer
from ...lsprotocol.server import SignatureHelp, SignatureHelpParams
from ...uri import uri_to_path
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


class SignatureHelpProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def execute(self) -> List[Signature]:
        row, col = self.params.jedi_rowcol()
        return self.script.get_signatures(row, col)

    @staticmethod
    def signature_to_string(signature: Signature) -> str:
        signature_string = signature.to_string()
        if len(signature_string) < 80:
            return signature_string

        # Flatten long signature
        name = signature.name
        params = ",\n".join([p.to_string() for p in signature.params])
        annotation = ""
        if return_type := getattr(signature._signature, "annotation_string"):
            annotation = f" -> {return_type}"

        return f"{name}(\n{indent(params, prefix='  ')}\n){annotation}"

    def build_item(self, signatures: List[Signature]) -> List[dict]:
        # We has difficulties to get which active signature on aoverloaded function.
        label = "\n".join([self.signature_to_string(s) for s in signatures])
        documentation = ""
        if docstring := signatures[0].docstring(raw=True):
            documentation = f"<pre>{escape(docstring, quote=False)}</pre>\n\n"

        return [
            {
                "label": label,
                "documentation": documentation,
            }
        ]

    def get_signature(self) -> Dict[str, Any]:
        try:
            candidates = self.execute()
        except Exception:
            candidates = []

        if not candidates:
            return None

        return {
            "signatures": self.build_item(candidates),
            "activeSignature": 0,
        }


class DocumentSignatureHelpMixin(BaseServer):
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
