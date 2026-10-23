from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, List, Optional

from parso import parse as ast_parse
from parso.python.tree import Function
from rope.refactor.change_signature import (
    ArgumentAdder,
    ArgumentNormalizer,
    ArgumentRemover,
    ArgumentReorderer,
    ChangeSignature,
)

from ....lsprotocol.lsprotocol import (
    ApplyWorkspaceEditParams,
    CodeActionKind,
    Command,
    Diagnostic,
    Position,
    Range,
)
from ....session import Document
from ....utils import make_default
from ...rope_helper import calculate_offset, changeset_to_rpc, get_project, get_resource
from ...text_document.code_action_registry import REGISTRY as CODE_ACTION_REGISTRY
from .command_registry import REGISTRY, CommandExecutor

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


def normalize_arguments_command(file_name: Path, pos: Position) -> Command:
    args = NormalizeArgumens(file_name, pos)
    return Command("Normalize arguments", "", NORMALIZE_ARGUMENT_COMMAND, [args])


@dataclass
class RemoveArgument(ChangeSignatureArguments):
    index: int
    arguments: Optional[List[str]] = None


def remove_argument_command(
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


def add_argument_command(
    file_name: Path, pos: Position, arguments: Optional[List[str]] = None
) -> Command:
    args = make_default(AddArgument, file_name, pos, arguments=arguments)
    return Command("Add argument...", "", ADD_ARGUMENT_COMMAND, [args])


@dataclass
class ReorderArguments(ChangeSignatureArguments):
    new_order: List
    arguments: Optional[List[str]] = None


def reorder_arguments_command(
    file_name: Path, pos: Position, arguments: Optional[List[str]] = None
) -> Command:
    args = make_default(ReorderArguments, file_name, pos, arguments=arguments)
    return Command("Reorder arguments...", "", REORDER_ARGUMENT_COMMAND, [args])


@CODE_ACTION_REGISTRY.register(CodeActionKind.Refactor)
def do_change_signature(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))
    if not leaf:
        return []

    parent = leaf.parent
    if parent.type != "funcdef":
        return []

    func: Function = parent
    row, col = func.name.start_pos
    func_pos = Position(row - 1, col)
    arguments = [p.name.value for p in func.get_params()]

    yield from (
        normalize_arguments_command(file_name, func_pos),
        add_argument_command(file_name, func_pos, arguments),
        remove_argument_command(file_name, func_pos, arguments),
        reorder_arguments_command(file_name, func_pos, arguments),
    )


@REGISTRY.register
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


@REGISTRY.register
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


@REGISTRY.register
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


@REGISTRY.register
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
