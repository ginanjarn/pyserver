"""command registry"""

from ....rpc import RPC


class CommandExecutor:
    command: str

    def __init__(self, rpc: RPC, execute_command_params: dict):
        self.rpc = rpc
        self.params = execute_command_params

    def execute(self):
        """"""


class CommandRegistry:
    """Command Registry"""

    def __init__(self):
        self._command_map = {}

    def register(self,cls):
        try:
            self._command_map[cls.command] = cls
        except AttributeError as err:
            raise ValueError(
                f"class must inherited from {CommandExecutor}"
            ) from err
        return cls


    def execute(self, rpc: RPC, execute_command_params: dict) -> None:
        cls = self._command_map[execute_command_params["command"]]
        executor: CommandExecutor = cls(rpc, execute_command_params)
        executor.execute()


REGISTRY = CommandRegistry()
