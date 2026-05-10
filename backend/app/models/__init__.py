"""SQLAlchemy models. Importing this package registers every table on Base.metadata."""

from .agent import AgentAction, AgentPlan, AgentRequest
from .approval import ApprovalRequest
from .audit import AuditEvent
from .context import ContextEdge, ContextNode
from .organization import Organization
from .permission import Permission, Role
from .policy import Policy
from .source import Document, Message, Source
from .task import Task
from .types import Vector384
from .user import User
from .workflow import Workflow, WorkflowRun


def register_models() -> None:
    """No-op; importing this module is enough to register tables. Kept for clarity."""
    return None


__all__ = [
    "AgentAction",
    "AgentPlan",
    "AgentRequest",
    "ApprovalRequest",
    "AuditEvent",
    "ContextEdge",
    "ContextNode",
    "Document",
    "Message",
    "Organization",
    "Permission",
    "Policy",
    "Role",
    "Source",
    "Task",
    "User",
    "Vector384",
    "Workflow",
    "WorkflowRun",
    "register_models",
]
