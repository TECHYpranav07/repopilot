"""
FastAPI application factory for RepoPilot.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from repopilot.config import settings
from repopilot.api.routes import router


def create_app() -> FastAPI:
    """
    Creates and configures the FastAPI application instance.
    """
    app = FastAPI(
        title="RepoPilot API",
        description="Backend service for RepoPilot autonomous GitHub repository debugging agent.",
        version="0.1.0",
        debug=settings.debug,
    )

    # Cross-Origin Resource Sharing
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register API routers
    app.include_router(router)

    return app
