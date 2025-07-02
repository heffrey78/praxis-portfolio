import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple

from fastapi import Request

from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer


class WebhookAdapter(ABC):
    pipeline_id: str = "text_analysis"

    @abstractmethod
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Return pipeline params and metadata."""

    async def run_pipeline(self, params: Dict[str, Any]) -> str:
        container = DependencyContainer()
        orchestrator = container.get_orchestrator()
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(self.pipeline_id, params)
        context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        context.update(params)
        asyncio.create_task(orchestrator.run_pipeline(self.pipeline_id, context))
        return task_id

    @abstractmethod
    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        """Send a response back to the webhook origin.

        Concrete adapters must implement this to deliver the final pipeline
        result (plus any adapter‐specific extras) back to the invoking
        service.
        """

        raise NotImplementedError
