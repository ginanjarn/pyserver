from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

from rope.refactor.change_signature import (
    ArgumentAdder,
    ArgumentNormalizer,
    ArgumentRemover,
    ArgumentReorderer,
    ChangeSignature,
)

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    Command,
    Position,
)
from ....utils import make_default
from .command_registry import CommandExecutor, registry
from .rope_helper import (
    calculate_offset,
    changeset_to_rpc,
    get_project,
    get_resource,
)

CHANGE_SIGNATURE = "pyserver.refactor.changeSignature"
NORMALIZE_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.normalize"
ADD_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.add"
REMOVE_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.remove"
REORDER_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.reorder"


@dataclass
class ChangeSignatureArguments:
    file_name: Path
    pos: Position


@dataclass
class NormalizeArgumens(ChangeSignatureArguments):
    """"""


def new_normalize_arguments_command(file_name: Path, pos: Position) -> Command:
    args = NormalizeArgumens(file_name, pos)
    return Command("Normalize arguments", "", NORMALIZE_ARGUMENT_COMMAND, [args])


@dataclass
class RemoveArgument(ChangeSignatureArguments):
    index: int
    arguments: Optional[List[str]] = None


def new_remove_argument_command(
    file_name: Path, pos: Position, arguments: Optional[List[str]] = None
) -> Command:
    args = make_default(RemoveArgument, file_name, pos, arguments=arguments)
    return Command("Remove argument...", "", REMOVE_ARGUMENT_COMMAND, [args])


@dataclass
class AddArgument(ChangeSignatureArguments):
    index: int
    name: str
    default: Optional[Any] = None
    value: Optional[Any] = None
    arguments: Optional[List[str]] = None


def new_add_argument_command(
    file_name: Path, pos: Position, arguments: Optional[List[str]] = None
) -> Command:
    args = make_default(AddArgument, file_name, pos, arguments=arguments)
    return Command("Add argument...", "", ADD_ARGUMENT_COMMAND, [args])


@dataclass
class ReorderArguments(ChangeSignatureArguments):
    new_order: List
    arguments: Optional[List[str]] = None


def new_reorder_arguments_command(
    file_name: Path, pos: Position, arguments: Optional[List[str]] = None
) -> Command:
    args = make_default(ReorderArguments, file_name, pos, arguments=arguments)
    return Command("Reorder arguments...", "", REORDER_ARGUMENT_COMMAND, [args])


@registry.register
class NormalizeArguments(CommandExecutor):
    command = NORMALIZE_ARGUMENT_COMMAND

    def execute(self):
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), argument.pos)

        normalized_change = ChangeSignature(project, resource, offset).get_changes(
            [ArgumentNormalizer()]
        )
        edit = changeset_to_rpc(normalized_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@registry.register
class AddFunctionArgument(CommandExecutor):
    command = ADD_ARGUMENT_COMMAND

    def execute(self):
        argument: AddArgument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), argument.pos)

        changed_signature_change = ChangeSignature(
            project, resource, offset
        ).get_changes(
            [
                ArgumentAdder(
                    argument.index, argument.name, argument.default, argument.value
                )
            ]
        )
        edit = changeset_to_rpc(changed_signature_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@registry.register
class RemoveFunctionArgument(CommandExecutor):
    command = REMOVE_ARGUMENT_COMMAND

    def execute(self):
        argument: RemoveArgument = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), argument.pos)

        changed_signature_change = ChangeSignature(
            project, resource, offset
        ).get_changes([ArgumentRemover(argument.index)])
        edit = changeset_to_rpc(changed_signature_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@registry.register
class ReorderFunctionArguments(CommandExecutor):
    command = REORDER_ARGUMENT_COMMAND

    def execute(self):
        argument: ReorderArguments = self.params.arguments[0]

        root_path = self.server.session.root_path
        file_path = Path(argument.file_name)

        project = get_project(root_path, self.server.session)
        resource = get_resource(project, file_path)
        offset = calculate_offset(resource.read(), argument.pos)

        changed_signature_change = ChangeSignature(
            project, resource, offset
        ).get_changes([ArgumentReorderer(argument.new_order, "None")])
        edit = changeset_to_rpc(changed_signature_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
