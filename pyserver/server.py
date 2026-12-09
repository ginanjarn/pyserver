"""Server"""

from .features.document_synchronization_mixin import DocumentSynchronizationMixin
from .features.initialize_mixin import InitializeMixin
from .features.text_document.code_action_mixin import DocumentCodeActionMixin
from .features.text_document.completion_mixin import DocumentCompletionMixin
from .features.text_document.definition_mixin import DocumentDefinitionMixin
from .features.text_document.diagnostic_mixin import DocumentDiagnosticMixin
from .features.text_document.formatting_mixin import DocumentFormattingMixin
from .features.text_document.hover_mixin import DocumentHoverMixin
from .features.text_document.prepare_rename_mixin import DocumentPepareRenameMixin
from .features.text_document.reference_mixin import DocumentReferenceMixin
from .features.text_document.rename_mixin import DocumentRenameMixin
from .features.text_document.signature_help_mixin import DocumentSignatureHelpMixin
from .features.text_document.symbol_mixin import DocumentSymbolMixin
from .features.text_document.type_definition_mixin import DocumentTypeDefinitionMixin
from .features.workspace.execute_command_mixin import WorkspaceExecuteCommandMixin
from .rpc import RPC


class Server(
    RPC,
    InitializeMixin,
    DocumentCompletionMixin,
    DocumentDefinitionMixin,
    DocumentDiagnosticMixin,
    DocumentFormattingMixin,
    DocumentHoverMixin,
    DocumentPepareRenameMixin,
    DocumentRenameMixin,
    DocumentReferenceMixin,
    DocumentSignatureHelpMixin,
    DocumentSymbolMixin,
    DocumentSynchronizationMixin,
    DocumentTypeDefinitionMixin,
    DocumentCodeActionMixin,
    WorkspaceExecuteCommandMixin,
):
    """Server implementation"""
