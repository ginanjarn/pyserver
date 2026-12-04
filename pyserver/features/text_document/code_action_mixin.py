from typing import List, Union

from ...lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ...lsprotocol.server import CodeAction, CodeActionParams, Command
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from .code_action_registry import REGISTRY as CODE_ACTION_REGISTRY


class DocumentCodeActionMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.codeActionProvider = True

    def handle_code_action_request(
        self, context: dict, params: CodeActionParams
    ) -> Union[List[Union[Command, CodeAction]], None]:

        document = self.session.get_document(uri_to_path(params.textDocument.uri))
        text_range = params.range
        diagnostics = params.context.get("diagnostics", [])
        only = params.context.get("only", [])
        return CODE_ACTION_REGISTRY.get_code_actions(
            document, text_range, diagnostics, only
        )
