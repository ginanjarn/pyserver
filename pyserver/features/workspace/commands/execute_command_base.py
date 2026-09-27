""""""

from abc import ABC, abstractmethod
from typing import Dict, List, Callable, Any

from ....base_server import BaseServer
from ....lsprotocol.lsprotocol import ExecuteCommandParams


class ExecuteCommandBase(ABC):
    def __init__(self, server: BaseServer) -> None:
        self.base_server = server
        self.command_map: Dict[str : Callable[[List[Any]], None]] = {}

        self.register_command()

    def execute(self, params: ExecuteCommandParams) -> None:
        """execute command"""
        self.command_map[params.command](params.arguments)

    @abstractmethod
    def register_command(self):
        """register command executor"""
