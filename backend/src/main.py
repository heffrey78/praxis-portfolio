from contextlib import asynccontextmanager
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncGenerator,
    Awaitable,
    Callable,
    Dict,
    Optional,
    Type,
)

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.openapi.utils import get_openapi

if TYPE_CHECKING:
    from types import ModuleType

    from strawberry import Schema


class _FallbackGraphQLRouter:
    """Fallback GraphQL router when strawberry is not installed."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError(
            "GraphQL support requires the 'strawberry' extra. Install praxis[graphql] to enable."
        )


# strawberry is optional for unit-tests that don't hit GraphQL routes
# GraphQL optional dependency ----------------------------------------------
_graphql_available = False
GraphQLRouter: Type[Any] = _FallbackGraphQLRouter

try:
    from strawberry.fastapi import GraphQLRouter as _StrawberryGraphQLRouter

    GraphQLRouter = _StrawberryGraphQLRouter
    _graphql_available = True
except ModuleNotFoundError:  # pragma: no cover
    pass


# from fastapi.middleware.gzip import GZipMiddleware
# from slowapi import Limiter, _rate_limit_exceeded_handler
# from slowapi.util import get_remote_address
# from slowapi.errors import RateLimitExceeded
# from slowapi.middleware import SlowAPIMiddleware
def _safe_import(path: str) -> Optional["ModuleType"]:
    try:
        module = __import__(path, fromlist=["*"])  # noqa: WPS421
        return module
    except ModuleNotFoundError as exc:  # pragma: no cover
        # During unit-tests many heavy optional deps are absent.
        import logging

        logging.getLogger(__name__).warning("Optional module %s missing: %s", path, exc)
        return None


# Optional API sub-modules ---------------------------------------------------

agent = _safe_import("src.api.agent")
agent_sessions = _safe_import("src.api.agent_sessions")
chat = _safe_import("src.api.chat")
chat_models = _safe_import("src.api.chat_models")
evaluation = _safe_import("src.api.evaluation")
models = _safe_import("src.api.models")
pipeline = _safe_import("src.api.pipeline")
plugin = _safe_import("src.api.plugin")

# Webhooks routers (may depend on external libs)
webhook_router_mod = _safe_import("src.api.webhooks.router")
if webhook_router_mod:
    webhook_router = getattr(webhook_router_mod, "router", None)
    slack_v1_router = getattr(webhook_router_mod, "v1_router", None)
else:
    webhook_router = None
    slack_v1_router = None
# noqa directive avoids import-order lint error because dynamic optional
# imports above must run before loading configuration.
from src.config import settings  # noqa: E402
from src.logger import get_logger  # noqa: E402
from src.utils.helpers import get_current_timestamp  # noqa: E402

# Initialize GraphQL-related variables
schema: Optional["Schema"] = None
get_context: Optional[Callable[[], Awaitable[Any]]] = None

if _graphql_available:
    try:
        from src.graphql.context import get_context as _get_context
        from src.graphql.schema import schema as _schema

        schema = _schema
        get_context = _get_context
    except ImportError:  # pragma: no cover
        _graphql_available = False

# limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])


async def init_db() -> None:
    pass


logger = get_logger()


# Create a custom subclass of FastAPI with overridden openapi method
class CustomFastAPI(FastAPI):
    def openapi(self) -> Dict[str, Any]:
        if self.openapi_schema:
            return self.openapi_schema
        openapi_schema = get_openapi(
            title=settings.APP_NAME,
            version=settings.VERSION,
            description="A production-grade FastAPI API designed for building chatbots.",
            routes=self.routes,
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
        self.openapi_schema = openapi_schema
        return self.openapi_schema


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    # Startup
    await init_db()
    logger.info("Application startup")
    yield
    # Shutdown
    logger.info("Application shutdown")


app = CustomFastAPI(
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

# ------------------------------------------------------------
# GraphQL route (optional)
# ------------------------------------------------------------

if _graphql_available and schema is not None and get_context is not None:
    graphql_app = GraphQLRouter(
        schema,
        context_getter=get_context,
    )
    app.include_router(graphql_app, prefix="/graphql")


# Register routers only if their modules were successfully imported.
if models and hasattr(models, "router"):
    app.include_router(models.router, prefix="/api", tags=["Models"])
if chat_models and hasattr(chat_models, "router"):
    app.include_router(chat_models.router, prefix="/api", tags=["Chat Models"])
if chat and hasattr(chat, "router"):
    app.include_router(chat.router, prefix="/api", tags=["Chat"])
if pipeline and hasattr(pipeline, "router"):
    app.include_router(pipeline.router, prefix="/api", tags=["Pipelines"])
if plugin and hasattr(plugin, "router"):
    app.include_router(plugin.router, prefix="/api/v1", tags=["Plugins"])
if agent and hasattr(agent, "router"):
    app.include_router(agent.router, prefix="/api/v1", tags=["Agents"])
if agent_sessions and hasattr(agent_sessions, "router"):
    app.include_router(agent_sessions.router, prefix="/api/v1", tags=["Agent Sessions"])
if evaluation and hasattr(evaluation, "router"):
    app.include_router(evaluation.router, prefix="/api", tags=["Evaluation"])
if webhook_router is not None:
    app.include_router(webhook_router)
if slack_v1_router is not None:
    app.include_router(slack_v1_router)


@app.get("/")
async def root(_request: Request) -> Dict[str, str]:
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
