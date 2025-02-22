import strawberry
from strawberry.types import Info
from typing import List, Optional
from datetime import datetime
from src.graphql.context import GraphQLContext


@strawberry.type
class Query:
    @strawberry.field
    async def hello(self) -> str:
        return "Hello World"


@strawberry.type
class Mutation:

    @strawberry.mutation
    async def placeholder(self) -> bool:
        return True


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    extensions=[
        # This will depend on how you're setting up your GraphQL server
    ],
)
