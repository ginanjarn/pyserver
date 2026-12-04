""""""

from typing import Any, Optional

from ..lsprotocol.lsprotocol import ClientCapabilities, ServerCapabilities
from ..lsprotocol.server import Server as LSServer
from ..rpc import Context, Method, Result
from ..session import Session


class BaseFeature(LSServer):
    """"""

    session: Session

    def fill_capabilities(
        self, capabilities: ServerCapabilities, client_capabilities: ClientCapabilities
    ) -> None:
        """fill capabilities compatible with client capabilities"""

    def _handle(
        self, context: Context, method: Method, param_or_result: Optional[Any] = None
    ) -> Optional[Result]:
        return self.handle(context, method, param_or_result)
