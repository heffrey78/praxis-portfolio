class StepConfig:
    def __init__(self, name: str, plugin: str, depends_on: list[str]):
        self.name = name
        self.plugin = plugin
        self.depends_on = depends_on
