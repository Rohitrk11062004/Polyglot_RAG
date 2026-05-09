"""
Upload + ask (compat) API surface.

Implementation stays in ``src.api.routes.compat``; this package is the stable import path.
"""

from src.api.routes.compat import router as compat_router

__all__ = ["compat_router"]
