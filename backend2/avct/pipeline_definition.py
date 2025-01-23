from .step_config import StepConfig

class PipelineDefinition:
    def __init__(self, id: str, steps: list[StepConfig]):
        self.id = id
        self.steps = steps
