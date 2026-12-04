import logging
from collections import namedtuple
from typing import List

from ..lsprotocol.lsprotocol import (
    ClientCapabilities,
    LanguageKind,
    ServerCapabilities,
    TextDocumentContentChangeEvent,
    TextDocumentSyncKind,
)
from ..lsprotocol.server import (
    DidChangeTextDocumentParams,
    DidCloseTextDocumentParams,
    DidOpenTextDocumentParams,
    DidSaveTextDocumentParams,
)
from ..session import Document
from ..uri import uri_to_path
from .base_feature import BaseFeature

LOGGER = logging.getLogger(__name__)
LineCharacter = namedtuple("LineCharacter", ["line", "character"])


class DocumentSynchronizationMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.textDocumentSync.openClose = True
        capabilities.textDocumentSync.change = TextDocumentSyncKind.Incremental
        capabilities.textDocumentSync.save = True

    def handle_did_open_text_document_notification(
        self, context: dict, params: DidOpenTextDocumentParams
    ) -> None:

        if params.textDocument.languageId != LanguageKind.Python:
            LOGGER.warning("Invalid language id, expected: %s", LanguageKind.Python)
            return

        document = Document(
            uri_to_path(params.textDocument.uri),
            params.textDocument.text,
            params.textDocument.version,
        )
        self.session.add_document(document)

        # publish diagnostics
        self._publish_diagnostics(params.textDocument)

    def handle_did_save_text_document_notification(
        self, context: dict, params: DidSaveTextDocumentParams
    ) -> None:
        # publish diagnostics
        self._publish_diagnostics(params.textDocument)

    def handle_did_close_text_document_notification(
        self, context: dict, params: DidCloseTextDocumentParams
    ) -> None:
        self.session.delete_document(uri_to_path(params.textDocument.uri))

    def handle_did_change_text_document_notification(
        self, context: dict, params: DidChangeTextDocumentParams
    ) -> None:
        document = self.session.get_document(uri_to_path(params.textDocument.uri))
        document.text = self._apply_content_changes(
            document.text, params.contentChanges
        )
        document.version = params.textDocument.version

        # publish diagnostics
        self._publish_diagnostics(params.textDocument)

    def _apply_content_changes(
        self, origin: str, changes: List[TextDocumentContentChangeEvent]
    ) -> str:

        line_end = "\n"
        lines = origin.split(line_end)

        for change in changes:
            # If only a text is provided it is considered to be the full content of the document.
            if not change.range:
                return change.text

            srow, scol = LineCharacter(**change.range.start)
            erow, ecol = LineCharacter(**change.range.end)
            new_text = change.text

            insert = "".join([lines[srow][:scol], new_text, lines[erow][ecol:]])
            lines = lines[:srow] + insert.split(line_end) + lines[erow + 1 :]

        return line_end.join(lines)
