from typing import Optional

from strawberry.fastapi import BaseContext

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

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


async def get_context() -> GraphQLContext:
    context = GraphQLContext()
    await context.__aenter__()
    return context
