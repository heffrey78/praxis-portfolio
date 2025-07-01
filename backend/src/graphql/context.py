from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from strawberry.fastapi import BaseContext
else:
    # strawberry is optional in many test environments.
    try:
        from strawberry.fastapi import BaseContext
    except ModuleNotFoundError:  # pragma: no cover

        class BaseContext:  # noqa: D401
            """Fallback stub when *strawberry* dependency is absent."""

            async def __aenter__(self) -> Any:
                return self

            async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:  # noqa: D401
                return False


from src.core.dependency_container import DependencyContainer


class GraphQLContext(BaseContext):
    def __init__(self) -> None:
        super().__init__()
        self.container: Optional[DependencyContainer] = None

    async def __aenter__(self) -> "GraphQLContext":
        # Initialize the container here, in the async context
        if self.container is None:
            self.container = DependencyContainer()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        return False


async def get_context() -> GraphQLContext:
    context = GraphQLContext()
    await context.__aenter__()
    return context
