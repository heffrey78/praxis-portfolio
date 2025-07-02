"""GraphQL schema definition for Praxis API."""

import strawberry

from .agent import AgentQuery
from .chat_model import ChatModelQuery
from .model import ModelQuery
from .pipeline import Mutation as PipelineMutation
from .pipeline import Query as PipelineQuery
from .plugin import PluginQuery


@strawberry.type
class Query(PipelineQuery, PluginQuery, AgentQuery, ModelQuery, ChatModelQuery):
    """Root query type that combines all available queries."""


@strawberry.type
class Mutation(PipelineMutation):
    """Root mutation type that combines all available mutations."""

    # Add fields from other mutation types here if they exist
    # e.g., plugin: PluginMutation = strawberry.field(resolver=lambda: PluginMutation())


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    extensions=[
        # This will depend on how you're setting up your GraphQL server
    ],
)
