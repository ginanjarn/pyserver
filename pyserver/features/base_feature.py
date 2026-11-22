""""""

from typing import Any, Optional

from ..lsprotocol.server import Server as LSServer
from ..rpc import Context, Method, Result
from ..session import Session


class BaseFeature(LSServer):
    """"""

    session: Session

    def _handle(
        self, context: Context, method: Method, param_or_result: Optional[Any] = None
    ) -> Optional[Result]:
        return self.handle(context, method, param_or_result)
