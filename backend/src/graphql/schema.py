"""GraphQL schema definition for Praxis API."""
import strawberry
from strawberry.types import Info
from typing import List, Optional, Dict, Any
from datetime import datetime
from .context import GraphQLContext
from .pipeline import Query as PipelineQuery, Mutation as PipelineMutation, PipelineDefinition, RerunStepResponse
from .plugin import PluginQuery
from .agent import AgentQuery
from .model import ModelQuery
from .chat_model import ChatModelQuery


@strawberry.type
class Query(PipelineQuery, PluginQuery, AgentQuery, ModelQuery, ChatModelQuery):
    """Root query type that combines all available queries."""
    pass


@strawberry.type
class Mutation(PipelineMutation):
    """Root mutation type that combines all available mutations."""
    # Add fields from other mutation types here if they exist
    # e.g., plugin: PluginMutation = strawberry.field(resolver=lambda: PluginMutation())
    pass


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    extensions=[
        # This will depend on how you're setting up your GraphQL server
    ],
)
