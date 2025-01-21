from enum import Enum, auto

class AnalysisTypes(Enum):
    SUMMARIZATION = auto()
    CHAPTER_DETECTION = auto()
    ERROR_DETECTION = auto()
    
    def __str__(self):
        return self.name.lower().replace('_', ' ')