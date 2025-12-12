"""API routes."""

from .auth import router as auth_router
from .events import router as events_router
from .files import router as files_router
from .genomics import router as genomics_router
from .health import router as health_router
from .jobs import router as jobs_router
from .projects import router as projects_router
from .reports import router as reports_router
from .samples import router as samples_router
from .settings import router as settings_router
from .variants import router as variants_router


__all__ = [
    "auth_router",
    "events_router",
    "files_router",
    "genomics_router",
    "health_router",
    "jobs_router",
    "projects_router",
    "reports_router",
    "samples_router",
    "settings_router",
    "variants_router",
]
