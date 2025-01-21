from dataclasses import dataclass
from typing import Dict


@dataclass
class ProcessingOptions:
    """Structured container for processing options."""
    # Basic options
    transcript: bool = True
    transcript_errors: bool = True
    overwrite: bool = False
    chapters: bool = False
    transcript_summary: bool = False
    chapter_summary: bool = False
    qa_generation: bool = False
    mp3_download: bool = False
    overview: bool = True  # Added overview option, True by default
    
    # Visual processing options
    main_speaker_detection: bool = False
    key_image_time_stamps: bool = False
    scene_detection: bool = False
    ocr_extraction: bool = False  # Added OCR option


    @classmethod
    def from_dict(cls, options_dict: Dict[str, bool]) -> 'ProcessingOptions':
        """Create ProcessingOptions from a dictionary."""
        return cls(
            # Basic options - transcript and error fixing are always True
            transcript=True,
            transcript_errors=True,
            overwrite=options_dict.get('overwrite', False),
            chapters=options_dict.get('chapters', False),
            transcript_summary=options_dict.get('transcriptSummary', False),
            chapter_summary=options_dict.get('chapterSummary', False),
            qa_generation=options_dict.get('qaGeneration', False),  
            mp3_download=options_dict.get('mp3Download', False),
            overview=options_dict.get('overview', True),  # Added overview option
            
            # Visual processing options
            key_image_time_stamps=options_dict.get('keyImageTimeStamps', False),
            main_speaker_detection=options_dict.get('mainSpeakerDetection', False),
            scene_detection=options_dict.get('sceneDetection', False),
            ocr_extraction=options_dict.get('ocrText', False),  # Added OCR option
        )