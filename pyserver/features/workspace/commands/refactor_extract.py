from dataclasses import dataclass
from pathlib import Path
from typing import Union

from rope.refactor.extract import ExtractMethod, ExtractVariable

from ....lsprotocol.lsprotocol import ApplyWorkspaceEditParams, Command, Range
from ....utils import make_default
from .command_registry import CommandExecutor, registry
from .rope_helper import calculate_offset, changeset_to_rpc, get_project, get_resource

EXTRACT = "pyserver.refactor.extract"
EXTRACT_VARIABLE_COMMAND = f"{EXTRACT}.variable"
EXTRACT_METHOD_COMMAND = f"{EXTRACT}.method"


@dataclass
class _ExtractArguments:
    file_name: Path
    text_range: Range
    extract_name: str


@dataclass
class ExtractMethodArguments(_ExtractArguments):
    """"""


@dataclass
class ExtractVariableArguments(_ExtractArguments):
    """"""


def get_extractor(command: str) -> Union[ExtractVariable, ExtractMethod]:
    extractors = {
        EXTRACT_VARIABLE_COMMAND: ExtractVariable,
        EXTRACT_METHOD_COMMAND: ExtractMethod,
    }
    return extractors[command]


def extract_variable_command(
    file_name: Path, text_range: Range, extract_name: str = ""
) -> Command:
    return Command(
        "Extract as variable",
        "",
        EXTRACT_VARIABLE_COMMAND,
        [ExtractVariableArguments(file_name, text_range, extract_name)],
    )


def extract_method_command(
    file_name: Path, text_range: Range, extract_name: str = ""
) -> Command:
    return Command(
        "Extract as method",
        "",
        EXTRACT_METHOD_COMMAND,
        [ExtractMethodArguments(file_name, text_range, extract_name)],
    )


@registry.register
class RefactorExtractVariable(CommandExecutor):
    command = EXTRACT_VARIABLE_COMMAND

    def execute(self):
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        start = calculate_offset(resource.read(), argument.text_range.start)
        end = calculate_offset(resource.read(), argument.text_range.end)

        extracted_change = ExtractVariable(project, resource, start, end).get_changes(
            argument.extract_name
        )
        edit = changeset_to_rpc(extracted_change)
        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@registry.register
class RefactorExtractMethod(CommandExecutor):
    command = EXTRACT_METHOD_COMMAND

    def execute(self):
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        start = calculate_offset(resource.read(), argument.text_range.start)
        end = calculate_offset(resource.read(), argument.text_range.end)

        extracted_change = ExtractMethod(project, resource, start, end).get_changes(
            argument.extract_name
        )
        edit = changeset_to_rpc(extracted_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
