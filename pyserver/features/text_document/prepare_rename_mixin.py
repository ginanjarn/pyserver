import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Union

from jedi import Script

from ...lsprotocol.server import PrepareRenameParams, PrepareRenameResult
from ...uri import uri_to_path
from ..base_feature import BaseFeature
from ..jedi_helper import get_project

LOGGER = logging.getLogger(__name__)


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


class PrepareRenameProvider:
    def __init__(self, params: Params):
        self.params = params
        self.script = Script(
            self.params.text,
            path=self.params.file_path,
            project=get_project(self.params.workspace_path),
        )

    def get_rename_target(self) -> Optional[Dict[str, Any]]:
        """"""

        jedi_rowcol = self.params.jedi_rowcol()
        leaf = self.script._module_node.get_leaf_for_position(jedi_rowcol)

        # only rename identifier
        if (not leaf) or (leaf.type != "name"):
            return None

        definitions = self.script.goto(*jedi_rowcol, follow_imports=True)
        for name in definitions:
            if name.in_builtin_module():
                LOGGER.warning("unable rename 'builtin' object")
                return None

            # only rename object inside of project
            if not Path(name.module_path).relative_to(self.params.workspace_path):
                LOGGER.warning("unable rename object defined in external project")
                return None

        start, end = leaf.start_pos, leaf.end_pos
        return {
            "range": {
                "start": {"line": start[0] - 1, "character": start[1]},
                "end": {"line": end[0] - 1, "character": end[1]},
            },
            "placeholder": leaf.value,
        }


class DocumentPepareRenameMixin(BaseFeature):
    def handle_prepare_rename_request(
        self, context: dict, params: PrepareRenameParams
    ) -> Union[PrepareRenameResult, None]:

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
        service = PrepareRenameProvider(params)
        return service.get_rename_target()
