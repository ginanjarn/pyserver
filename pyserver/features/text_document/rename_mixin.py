from dataclasses import dataclass
from pathlib import Path
from typing import Union

from rope.refactor.rename import Rename

from ...lsprotocol.lsprotocol import ClientCapabilities, Position, ServerCapabilities
from ...lsprotocol.server import RenameParams, WorkspaceEdit
from ...session import Session
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from ..rope_helper import calculate_offset, changeset_to_rpc, get_project, get_resource


@dataclass
class Params:
    session: Session
    workspace_path: Path
    file_path: Path
    pos: Position
    new_name: str


class RenameProvider:
    def __init__(self, params: Params):
        self.params = params

    def get_changes(self) -> dict:
        """"""
        project = get_project(self.params.workspace_path, self.params.session)
        resource = get_resource(project, self.params.file_path)
        offset = calculate_offset(resource.read(), self.params.pos)
        changer = Rename(project, resource, offset)

        changes = changer.get_changes(self.params.new_name)
        return changeset_to_rpc(changes)


class DocumentRenameMixin(BaseFeature):

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        super().fill_capabilities(capabilities, client_capabilities)
        capabilities.renameProvider = True

    def handle_rename_request(
        self, context: dict, params: RenameParams
    ) -> Union[WorkspaceEdit, None]:

        params = Params(
            self.session,
            self.session.root_path,
            uri_to_path(params.textDocument.uri),
            params.position,
            params.newName,
        )
        service = RenameProvider(params)
        return service.get_changes()
