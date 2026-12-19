from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nexus_iq.api.routes.analytics import router as analytics_router
from nexus_iq.api.routes.auth import router as auth_router
from nexus_iq.api.routes.automations import router as automations_router
from nexus_iq.api.routes.billing import router as billing_router
from nexus_iq.api.routes.copilot import router as copilot_router
from nexus_iq.api.routes.crm import router as crm_router
from nexus_iq.api.routes.database import router as database_router
from nexus_iq.api.routes.demo_data import router as demo_data_router
from nexus_iq.api.routes.health import router as health_router
from nexus_iq.api.routes.invitations import router as invitations_router
from nexus_iq.api.routes.organizations import router as organizations_router
from nexus_iq.api.routes.planner_analytics import router as planner_analytics_router
from nexus_iq.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.9.0",
        description="NEXUS IQ business intelligence API",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        if settings.app_env.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response
    for router in (
        health_router, database_router, auth_router, organizations_router, invitations_router,
        analytics_router, automations_router, billing_router, crm_router,
        planner_analytics_router, copilot_router, demo_data_router,
    ):
        app.include_router(router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
