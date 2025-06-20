# strawberry is optional in many test environments.
try:
    from strawberry.fastapi import BaseContext  # type: ignore
except ModuleNotFoundError:  # pragma: no cover

    class BaseContext:  # type: ignore[no-redef]  # noqa: D401
        """Fallback stub when *strawberry* dependency is absent."""

        async def __aenter__(self):  # noqa: D401
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):  # noqa: D401
            return False


from typing import Optional

from src.core.dependency_container import DependencyContainer


class GraphQLContext(BaseContext):
    def __init__(self):
        super().__init__()
        self.container: Optional[DependencyContainer] = None

    async def __aenter__(self):
        # Initialize the container here, in the async context
        if self.container is None:
            self.container = DependencyContainer()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> bool:  # noqa: D401
        return False


async def get_context() -> GraphQLContext:
    context = GraphQLContext()
    await context.__aenter__()
    return context
