from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Awaitable, Callable, Dict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.openapi.utils import get_openapi
from strawberry.fastapi import GraphQLRouter

# from fastapi.middleware.gzip import GZipMiddleware
# from slowapi import Limiter, _rate_limit_exceeded_handler
# from slowapi.util import get_remote_address
# from slowapi.errors import RateLimitExceeded
# from slowapi.middleware import SlowAPIMiddleware
from src.api import agent, chat, chat_models, evaluation, models, pipeline, plugin
from src.api.webhooks.router import router as webhook_router
from src.api.webhooks.router import v1_router as slack_v1_router
from src.config import settings
from src.graphql.context import get_context
from src.graphql.schema import schema
from src.logger import get_logger
from src.utils.helpers import get_current_timestamp

# limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])


async def init_db():
    pass


logger = get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:  # noqa: ARG001
    # Startup
    await init_db()
    logger.info("Application startup")
    yield
    # Shutdown
    logger.info("Application shutdown")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="A production-grade FastAPI API.",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
# ALLOWED_ORIGINS is used to specify which origins can access your API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# app.state.limiter = limiter
# app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# # Add SlowAPI middleware
# app.add_middleware(SlowAPIMiddleware)

# Add Gzip compression
# app.add_middleware(GZipMiddleware, minimum_size=1000, exclude_paths=["/v1/chat/completions"])


graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context,
)
app.include_router(graphql_app, prefix="/graphql")

app.include_router(models.router, prefix="/api", tags=["Models"])
app.include_router(chat_models.router, prefix="/api", tags=["Chat Models"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(pipeline.router, prefix="/api", tags=["Pipelines"])
app.include_router(plugin.router, prefix="/api/v1", tags=["Plugins"])
app.include_router(agent.router, prefix="/api/v1", tags=["Agents"])
app.include_router(evaluation.router, prefix="/api", tags=["Evaluation"])
app.include_router(webhook_router)
app.include_router(slack_v1_router)


@app.get("/")
async def root(request: Request):  # noqa: ARG001
    logger.info("Root endpoint accessed")
    return {"message": "Welcome to the API"}


# Add security headers
@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains"
    )
    return response


# Trusted Host Middleware
# ALLOWED_HOSTS is likely used to validate incoming requests server side
if settings.ENVIRONMENT != "test":
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS,
    )

# HTTPS Redirect Middleware (only in production)
if settings.ENVIRONMENT == "production":
    app.add_middleware(HTTPSRedirectMiddleware)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=settings.APP_NAME,
        version=settings.VERSION,
        description="A production-grade FastAPI API designed for building chatbots.",
        routes=app.routes,
    )
    openapi_schema["paths"]["/health"] = {
        "get": {
            "summary": "Health Check",
            "operationId": "health_check",
            "responses": {
                "200": {
                    "description": "Successful Response",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "status": {"type": "string"},
                                    "version": {"type": "string"},
                                    "timestamp": {"type": "integer"},
                                },
                            }
                        }
                    },
                }
            },
        }
    }
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi  # type: ignore[method-assign]


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "timestamp": get_current_timestamp(),
    }


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # logger.debug(f"Received request: {request.method} {request.url}")
    response = await call_next(request)
    # logger.debug(f"Returning response: {response.status_code}")
    return response


# @app.options("/")
# async def options_root():
#     return Response(status_code=200)
