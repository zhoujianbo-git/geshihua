from .upload import router as upload_router
from .search import router as search_router
from .chat import router as chat_router
from .sync import router as sync_router
from .feedback import router as feedback_router
from .auth import router as auth_router
from .permission import router as permission_router
from .history import router as history_router

__all__ = [
    "upload_router", "search_router", "chat_router", "sync_router",
    "feedback_router", "auth_router", "permission_router", "history_router"
]