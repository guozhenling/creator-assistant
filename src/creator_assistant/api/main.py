from fastapi import FastAPI

from creator_assistant.api.cover_paradigm_routes import router as cover_paradigm_router
from creator_assistant.api.local_video_routes import router as local_video_router
from creator_assistant.api.model_settings_routes import router as model_settings_router
from creator_assistant.api.routes import router
from creator_assistant.api.ui_options_routes import router as ui_options_router
from creator_assistant.api.workbench_routes import router as workbench_router


def create_app() -> FastAPI:
    """Factory used by tests; mirrors the module-level ``app`` instance."""
    application = FastAPI(
        title="Creator Assistant",
        description="Creator analytics and content-planning workbench for Douyin, Xiaohongshu and YouTube.",
    )
    application.include_router(router)
    application.include_router(workbench_router)
    application.include_router(model_settings_router)
    application.include_router(local_video_router)
    application.include_router(cover_paradigm_router)
    application.include_router(ui_options_router)
    return application


app = create_app()
