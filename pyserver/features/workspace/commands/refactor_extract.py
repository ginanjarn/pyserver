from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Literal, Union

from rope.base.exceptions import RefactoringError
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

COMMAND_NAME = "refactor_extract"


@dataclass
class ExtractArguments:
    file_name: Path
    text_range: Range
    target: Literal["method", "variable"]
    extract_name: str


@dataclass
class ExtractMethodArguments(ExtractArguments):
    target: str = field(default="method", init=False)


@dataclass
class ExtractVariableArguments(ExtractArguments):
    target: str = field(default="variable", init=False)


def get_extractor(target: str) -> Union[ExtractVariable, ExtractMethod]:
    extractors = {
        "variable": ExtractVariable,
        "method": ExtractMethod,
    }
    return extractors[target]


def new_command(
    file_name: Path,
    text_range: Range,
    target: Literal["method", "variable"],
    extract_name: str = "",
) -> Command:
    if target not in {"method", "variable"}:
        raise ValueError(
            f"Invalid extract target {target!r}. Expected 'method' or 'variable'."
        )

    title = f"Extract {target}"
    extract_name = extract_name or f"{target}1"
    return Command(
        title,
        "",
        COMMAND_NAME,
        [ExtractArguments(file_name, text_range, target, extract_name)],
    )


class ExecuteExtractMixin(ExecuteCommandBase):
    def register_command(self):
        super().register_command()
        self.command_map[COMMAND_NAME] = self.extract

    def extract(self, arguments: List[ExtractArguments]) -> None:
        try:
            edit = self._extract(arguments[0])
        except RefactoringError:
            return

        # update client
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.base_server.apply_workspace_edit_request(params)

    def _extract(self, argument: ExtractArguments) -> WorkspaceEdit:

        root_path = self.base_server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.base_server.session)
        resource = get_resource(project, file_path)
        start = calculate_offset(resource.read(), argument.text_range.start)
        end = calculate_offset(resource.read(), argument.text_range.end)

        extractor = get_extractor(argument.target)
        extracted_change = extractor(project, resource, start, end).get_changes(
            argument.extract_name
        )
        return RopeChangeToRPC(extracted_change).convert()
