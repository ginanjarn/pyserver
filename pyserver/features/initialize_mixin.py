from ..lsprotocol.client import InitializedParams, InitializeParams, InitializeResult
from ..lsprotocol.lsprotocol import (
    ClientCapabilities,
    PositionEncodingKind,
    ServerCapabilities,
)
from ..message import JSONDict
from ..session import WorkspaceFolder
from ..uri import uri_to_path
from ..version import __version__
from .base_feature import BaseFeature


class InitializeMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)

        capabilities.positionEncoding = PositionEncodingKind.UTF32

    def handle_initialize_request(
        self, context: dict, params: InitializeParams
    ) -> InitializeResult:
        if rootUri := params.rootUri:
            self.session.root_path = uri_to_path(rootUri)
        else:
            self.session.root_path = params.rootPath

        self.session.workspace_folders = {
            uri_to_path(f.uri): WorkspaceFolder(uri_to_path(f.uri), f.name)
            for f in params.workspaceFolders
        }

        capabilities = JSONDict()
        self.fill_capabilities(capabilities, params.capabilities)

        return {
            "capabilities": capabilities,
            "serverInfo": {"name": "pyserver", "version": __version__},
        }

    def handle_initialized_notification(
        self, context: dict, params: InitializedParams
    ) -> None:
        self.session.is_initialized = True
