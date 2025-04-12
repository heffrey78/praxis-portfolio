"""GraphQL schema definition for Praxis API."""
import strawberry
from strawberry.types import Info
from typing import List, Optional
from datetime import datetime
from src.graphql.context import GraphQLContext
from src.graphql.pipeline import Mutation as PipelineMutation
from src.graphql.pipeline import Query as PipelineQuery
from src.graphql.plugin import PluginQuery


@strawberry.type
class Query(PipelineQuery, PluginQuery):
    """Root query type that combines all available queries."""
    pass


@strawberry.type
class Mutation(PipelineMutation):
    """Root mutation type."""
    pass


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    extensions=[
        # This will depend on how you're setting up your GraphQL server
    ],
)
