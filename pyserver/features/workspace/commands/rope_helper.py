from os import PathLike
from pathlib import Path

from rope.base.change import (
    Change,
    ChangeContents,
    ChangeSet,
    CreateResource,
    MoveResource,
    RemoveResource,
)
from rope.base.libutils import path_to_resource
from rope.base.project import Project
from rope.base.resources import Resource

from ....lsprotocol.lsprotocol import (
    CreateFile,
    DeleteFile,
    Position,
    Range,
    RenameFile,
    TextDocumentEdit,
    TextDocumentIdentifier,
    TextEdit,
    WorkspaceEdit,
)
from ....session import DocumentNotFound, Session
from ....udiff import create_udiff, parse
from ....uri import path_to_uri
from ....utils import make_default


class LSPFileSystemCommands:
    """LSP implementation for 'rope.base.fscommands.FileSystemCommands'"""

    def __init__(self, session: Session):
        self.session = session

    def create_file(self, path: PathLike) -> None:
        Path(path).touch()

    def create_folder(self, path: PathLike) -> None:
        Path(path).mkdir(parents=True)

    def move(self, path: PathLike, new_location: PathLike) -> None:
        Path(path).rename(new_location)

    def remove(self, path: PathLike) -> None:
        p = Path(path)
        if p.is_dir():
            p.rmdir()
        else:
            p.unlink(missing_ok=True)

    def write(self, path: PathLike, data: bytes) -> None:
        Path(path).write_bytes(data)

    def read(self, path: PathLike) -> bytes:
        p = Path(path)
        try:
            # read from buffered document
            doc = self.session.get_document(p)
            return doc.text.encode()
        except DocumentNotFound:
            return p.read_bytes()


def get_project(root_path: PathLike, session: Session, **kwargs) -> Project:
    """"""
    fscommands = LSPFileSystemCommands(session)
    # rope raise error on windows path style ('\')
    return Project(Path(root_path).as_posix(), fscommands=fscommands, **kwargs)


def get_resource(project: Project, file_name: PathLike) -> Resource:
    """"""
    # get resource require relative path to root folder
    res_path = Path(file_name)
    # rope raise error on windows path style ('\')
    return path_to_resource(project, res_path.as_posix())


def calculate_offset(source: str, pos: Position) -> int:
    """"""
    lines = source.splitlines(keepends=True)
    line, character = (pos.line, pos.character)
    pre_offset = sum((len(l) for l in lines[:line]))
    return pre_offset + character


class RopeChangeToRPC:
    """"""

    def __init__(self, change: Change):
        self.change = change

    def convert(self):
        return self._convert(self.change)

    def _convert(self, change: Change):
        converter = {
            ChangeSet: self.convertChangeSet,
            ChangeContents: self.convertChangeContents,
            MoveResource: self.convertMoveResource,
            CreateResource: self.convertCreateResource,
            RemoveResource: self.convertRemoveResource,
        }
        return converter[type(change)](change)

    def convertChangeSet(self, change: ChangeSet):
        document_changes = [self._convert(child) for child in change.changes]
        return make_default(WorkspaceEdit, documentChanges=document_changes)

    def convertChangeContents(self, change: ChangeContents):
        file_name = change.resource.real_path
        old_contents = change.old_contents or change.resource.read()
        udiff = create_udiff(old_contents, change.new_contents)
        diff = parse(udiff)
        edits = []
        for hunk in diff.hunks:
            start_line = hunk.rm_start - 1
            start_offset = 0
            end_line = hunk.rm_end - 1
            end_offset = len(hunk.removed_lines[-1])
            new_text = hunk.new_text
            edit = TextEdit(
                Range(
                    Position(start_line, start_offset),
                    Position(end_line, end_offset),
                ),
                new_text,
            )
            edits.append(edit)
        return make_default(
            TextDocumentEdit,
            TextDocumentIdentifier(path_to_uri(file_name)),
            edits=edits,
        )

    def convertMoveResource(self, change: MoveResource):
        return make_default(
            RenameFile,
            kind="rename",
            oldUri=path_to_uri(change.resource.real_path),
            newUri=path_to_uri(change.new_resource.real_path),
        )

    def convertCreateResource(self, change: CreateResource):
        return make_default(
            CreateFile, kind="create", uri=path_to_uri(change.resource.real_path)
        )

    def convertRemoveResource(self, change: RemoveResource):
        return make_default(
            DeleteFile, kind="delete", uri=path_to_uri(change.resource.real_path)
        )


def changeset_to_rpc(change: ChangeSet) -> dict:
    return RopeChangeToRPC(change).convert()
