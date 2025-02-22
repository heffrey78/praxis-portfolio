import strawberry
from strawberry.types import Info
from typing import List, Optional
from datetime import datetime
from src.graphql.context import GraphQLContext
from src.graphql.pipeline_mutations import Mutation as PipelineMutation
from src.graphql.pipeline_mutations import Query as PipelineQuery


@strawberry.type
class Query(PipelineQuery):
    """Root query type."""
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
