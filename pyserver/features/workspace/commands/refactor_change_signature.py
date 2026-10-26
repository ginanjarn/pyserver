from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional

from parso import parse as ast_parse
from parso.python.tree import Function, Param
from rope.refactor.change_signature import (
    ArgumentAdder,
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
ADD_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.add"
REMOVE_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.remove"
REORDER_ARGUMENT_COMMAND = f"{CHANGE_SIGNATURE}.reorder"


@dataclass
class ChangeSignatureArguments:
    file_name: Path
    pos: Position


@dataclass
class RemoveArgument(ChangeSignatureArguments):
    index: int = -1
    arguments: Optional[List[str]] = None


def remove_argument_command(
    file_name: Path,
    pos: Position,
    index: int,
    arguments: List[str],
) -> Command:
    args = RemoveArgument(file_name, pos, index, arguments)
    return Command(
        f"Remove argument {arguments[index]!r}", "", REMOVE_ARGUMENT_COMMAND, [args]
    )


@dataclass
class AddArgument(ChangeSignatureArguments):
    index: int
    name: str
    default: Optional[str] = "None"
    value: Optional[str] = "None"
    arguments: Optional[List[str]] = None


def add_argument_command(
    file_name: Path, pos: Position, index: int, arguments: List[str]
) -> Command:
    name = "argument"
    if name in arguments:
        name = "argument1"
    args = AddArgument(file_name, pos, index, name, arguments=arguments)
    return Command("Add argument...", "", ADD_ARGUMENT_COMMAND, [args])


@dataclass
class ReorderArguments(ChangeSignatureArguments):
    new_order: List
    arguments: Optional[List[str]] = None


def shift_argument_left(
    file_name: Path, pos: Position, index: int, arguments: List[str]
):
    new_order = list(range(len(arguments)))
    temp = new_order[index]
    new_order[index] = new_order[index - 1]
    new_order[index - 1] = temp
    args = ReorderArguments(file_name, pos, new_order, arguments=arguments)
    return Command(
        f"Shift argument {arguments[index]!r} left",
        "",
        REORDER_ARGUMENT_COMMAND,
        [args],
    )


def shift_argument_right(
    file_name: Path, pos: Position, index: int, arguments: List[str]
):
    new_order = list(range(len(arguments)))
    temp = new_order[index]
    new_order[index] = new_order[index + 1]
    new_order[index + 1] = temp
    args = ReorderArguments(file_name, pos, new_order, arguments=arguments)
    return Command(
        f"Shift argument {arguments[index]!r} right",
        "",
        REORDER_ARGUMENT_COMMAND,
        [args],
    )


@CODE_ACTION_REGISTRY.register(CodeActionKind.Refactor)
def do_change_signature(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:

    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))
    if not leaf:
        return

    func: Function = None
    param: Param = None
    param_index = -1

    parent = leaf.parent
    if parent.type == "funcdef":
        func = parent

    if parent.type == "tfpdef":
        parent = parent.parent

    if parent.type == "param":
        param = parent
        param_index = param.position_index
        func = parent.search_ancestor("funcdef")

    if not func:
        return

    row, col = func.name.start_pos
    func_name_pos = Position(row - 1, col)
    arguments = [p.name.value for p in func.get_params()]

    if param_index > -1:
        yield remove_argument_command(file_name, func_name_pos, param_index, arguments)

    if len(arguments) > 1:
        shift_args = (file_name, func_name_pos, param_index, arguments)
        if param_index == 0:
            yield shift_argument_right(*shift_args)
        elif param_index == len(arguments) - 1:
            yield shift_argument_left(*shift_args)
        else:
            yield shift_argument_left(*shift_args)
            yield shift_argument_right(*shift_args)

    if arguments:
        if param_index == -1:
            if len(arguments) > 1:
                insert_index = len(arguments) - 1
            elif arguments[0] == "self":
                insert_index = 1
            else:
                insert_index = 0
        else:
            insert_index = param_index + 1
    else:
        insert_index = 0

    yield add_argument_command(file_name, func_name_pos, insert_index, arguments)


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

        index = max(argument.index, 0)
        if not argument.name:
            return

        changed_signature_change = ChangeSignature(
            project, resource, offset
        ).get_changes(
            [ArgumentAdder(index, argument.name, argument.default, argument.value)]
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

        if argument.index < 0:
            return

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

        if set(argument.new_order) != set(range(len(argument.arguments))):
            return

        changed_signature_change = ChangeSignature(
            project, resource, offset
        ).get_changes([ArgumentReorderer(argument.new_order, "None")])
        edit = changeset_to_rpc(changed_signature_change)

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
