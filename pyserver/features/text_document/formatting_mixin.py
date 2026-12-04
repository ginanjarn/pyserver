import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Union

import black

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ...lsprotocol.server import DocumentFormattingParams, TextEdit
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from . import diffutils

LOGGER = logging.getLogger(__name__)


@dataclass
class Params:
    file_path: Path
    text: str


class FormattingProvider:
    def __init__(self, params: Params):
        self.params = params

    def get_formatted(self) -> List[Dict[str, Any]]:
        text = self.params.text
        try:
            formatted_str = black.format_str(text, mode=black.Mode())
        except black.NothingChanged:
            formatted_str = ""

        except Exception as err:
            formatted_str = ""
            LOGGER.warning("Formatting error: %s", err)

        if not formatted_str:
            return None

        return diffutils.get_text_changes(self.params.text, formatted_str)


class DocumentFormattingMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.documentFormattingProvider = True

    def handle_document_formatting_request(
        self, context: dict, params: DocumentFormattingParams
    ) -> Union[List[TextEdit], None]:

        file_name = uri_to_path(params.textDocument.uri)
        document = self.session.get_document(file_name)

        params = Params(
            document.file_name,
            document.text,
        )
        service = FormattingProvider(params)
        return service.get_formatted()
