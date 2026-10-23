from dataclasses import dataclass
from pathlib import Path
from re import compile
from typing import Iterator, List

from parso import parse as ast_parse
from rope.base.change import ChangeSet
from rope.refactor.move import MoveGlobal, MoveMethod, MoveModule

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

REFACTOR_MOVE = "pyserver.refactor.move"
MOVE_MODULE_COMMAND = f"{REFACTOR_MOVE}.module"
MOVE_GLOBAL_COMMAND = f"{REFACTOR_MOVE}.global"
MOVE_METHOD_COMMAND = f"{REFACTOR_MOVE}.method"


@dataclass
class MoveArguments:
    file_name: Path


@dataclass
class MoveModuleArguments(MoveArguments):
    package_name: Path


def move_module_command(file_name: Path) -> Command:
    args = make_default(MoveModuleArguments, file_name=file_name)
    return Command("Move module...", "", MOVE_MODULE_COMMAND, [args])


@dataclass
class MoveMethodArguments(MoveArguments):
    pos: Position
    attr_name: str


def move_method_command(file_name: Path, pos: Position) -> Command:
    args = make_default(MoveMethodArguments, file_name=file_name, pos=pos)
    return Command("Move method...", "", MOVE_METHOD_COMMAND, [args])


@dataclass
class MoveGlobalArguments(MoveArguments):
    pos: Position
    module_name: Path


def move_global_command(file_name: Path, pos: Position) -> Command:
    args = make_default(MoveGlobalArguments, file_name=file_name, pos=pos)
    return Command("Move global...", "", MOVE_GLOBAL_COMMAND, [args])


@CODE_ACTION_REGISTRY.register(CodeActionKind.Refactor)
def do_move(
    document: Document, text_range: Range, diagnostics: List[Diagnostic]
) -> Iterator[Command]:
    file_name = document.file_name
    pos = text_range.start

    tree = ast_parse(document.text)
    leaf = tree.get_leaf_for_position((pos.line + 1, pos.character))

    yield move_module_command(file_name)

    if leaf:
        if node := leaf.search_ancestor("funcdef", "classdef"):
            if node.parent.type == "file_input":
                yield move_global_command(file_name, pos)

            parent = node.parent
            if parent.type == "suite":
                parent = parent.parent
            if node.type == "funcdef" and parent.type == "classdef":
                yield move_method_command(file_name, pos)


@REGISTRY.register
class RefactorMoveModule(CommandExecutor):
    command = MOVE_MODULE_COMMAND

    def execute(self):
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        project = get_project(root_path, self.server.session)

        resource = get_resource(project, argument.file_name)
        mover = MoveModule(project, resource)
        dest = get_resource(project, argument.package_name)
        edit = changeset_to_rpc(mover.get_changes(dest=dest))

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@REGISTRY.register
class RefactorMoveMethod(CommandExecutor):
    command = MOVE_METHOD_COMMAND

    def execute(self) -> ChangeSet:
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        project = get_project(root_path, self.server.session)

        resource = get_resource(project, argument.file_name)
        offset = calculate_offset(resource.read(), argument.pos)
        mover = MoveMethod(project, resource, offset)
        dest = argument.attr_name
        edit = changeset_to_rpc(mover.get_changes(dest_attr=dest))

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)


@REGISTRY.register
class RefactorMoveGlobal(CommandExecutor):
    command = MOVE_GLOBAL_COMMAND

    DOTTED_MODULE_PATTERN = compile(r"(?:[A-Za-z][\w+])(?:\.[A-Za-z][\w+])*")

    def execute(self) -> ChangeSet:
        argument = self.params.arguments[0]

        root_path = self.server.session.root_path
        project = get_project(root_path, self.server.session)

        resource = get_resource(project, argument.file_name)
        offset = calculate_offset(resource.read(), argument.pos)
        mover = MoveGlobal(project, resource, offset)
        if self.DOTTED_MODULE_PATTERN.match(argument.module_name):
            dest = argument.module_name
        else:
            dest = get_resource(project, argument.module_name)
        edit = changeset_to_rpc(mover.get_changes(dest=dest))

        params = make_default(ApplyWorkspaceEditParams, edit=edit)
        self.server.apply_workspace_edit_request(params)
