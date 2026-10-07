from dataclasses import dataclass
from pathlib import Path
from typing import List, Literal, Union

from rope.refactor.extract import ExtractMethod, ExtractVariable

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    Command,
    Range,
    WorkspaceEdit,
)
from ....utils import make_default
from .execute_command_base import ExecuteCommandBase
from .rope_helper import (
    RopeChangeToRPC,
    calculate_offset,
    get_project,
    get_resource,
)

EXTRACT_VARIABLE_COMMAND = "pyserver.refactor.extract.variable"
EXTRACT_METHOD_COMMAND = "pyserver.refactor.extract.method"


@dataclass
class ExtractArguments:
    file_name: Path
    text_range: Range
    extract_name: str


@dataclass
class ExtractMethodArguments(ExtractArguments):
    """"""


@dataclass
class ExtractVariableArguments(ExtractArguments):
    """"""


def get_extractor(command: str) -> Union[ExtractVariable, ExtractMethod]:
    extractors = {
        EXTRACT_VARIABLE_COMMAND: ExtractVariable,
        EXTRACT_METHOD_COMMAND: ExtractMethod,
    }
    return extractors[command]


def new_command(
    file_name: Path,
    text_range: Range,
    target: Literal["method", "variable"],
    extract_name: str = "",
) -> Command:

    command = (
        EXTRACT_VARIABLE_COMMAND if target == "variable" else EXTRACT_METHOD_COMMAND
    )
    extract_name = extract_name or f"{target}1"
    return Command(
        f"Extract to {target}",
        "",
        command,
        [ExtractArguments(file_name, text_range, extract_name)],
    )


class ExecuteExtractMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[EXTRACT_VARIABLE_COMMAND] = self.extract_variable
        self.command_map[EXTRACT_METHOD_COMMAND] = self.extract_method

    def extract_variable(self, arguments: List[ExtractVariableArguments]):
        edit = self._extract(EXTRACT_VARIABLE_COMMAND, arguments[0])
        self.apply(edit)

    def extract_method(self, arguments: List[ExtractMethodArguments]):
        edit = self._extract(EXTRACT_METHOD_COMMAND, arguments[0])
        self.apply(edit)

    def _extract(self, command: str, argument: ExtractArguments) -> WorkspaceEdit:

        root_path = self.base_server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.base_server.session)
        resource = get_resource(project, file_path)
        start = calculate_offset(resource.read(), argument.text_range.start)
        end = calculate_offset(resource.read(), argument.text_range.end)

        extractor = get_extractor(command)
        extracted_change = extractor(project, resource, start, end).get_changes(
            argument.extract_name
        )
        return RopeChangeToRPC(extracted_change).convert()

    def apply(self, edit: WorkspaceEdit) -> None:
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)
