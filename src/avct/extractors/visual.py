"""Visual content extraction functionality."""
import os
import logging
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import face_recognition
from PIL import Image
import pytesseract
from datetime import timedelta
import json
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
import yt_dlp

from ..core.base import ContentExtractor
from ..core.processing_options import ProcessingOptions
from ..core.metadata import VideoMetadataHandler

# Configure logger
logger = logging.getLogger(__name__)

class PipelineStage(ABC):
    """Base class for pipeline stages."""
    
    def log_stage_start(self):
        """Log stage start."""
        logger.info(f"Starting {self.__class__.__name__}")
    
    def log_stage_complete(self):
        """Log stage completion."""
        logger.info(f"Completed {self.__class__.__name__}")
    
    def validate_dependencies(self, context: Any) -> bool:
        """Validate stage dependencies."""
        return True
    
    @abstractmethod
    def process(self, context: Any) -> Any:
        """Process stage."""
        pass

@dataclass
class PipelineContext:
    """Holds state and data passed between pipeline stages."""
    video_url: str
    output_dir: Path
    video_path: Optional[Path] = None
    fps: Optional[float] = None
    total_frames: int = 0
    scenes: List[Tuple[float, np.ndarray, List[int]]] = None
    main_speaker_id: Optional[int] = None
    screenshots: List[Dict[str, Any]] = None
    face_embeddings: List[np.ndarray] = None
    face_counts: Dict[int, int] = None
    min_scene_length: float = 2.0
    threshold: float = 20.0
    min_segment_duration: float = 10.0
    enable_ocr: bool = False  # Added OCR flag
    video_title: Optional[str] = None  # Added video title field
    video_description: Optional[str] = None
    video_keywords: Optional[str] = None

    def __post_init__(self):
        """Initialize lists and dicts."""
        if self.scenes is None:
            self.scenes = []
        if self.screenshots is None:
            self.screenshots = []
        if self.face_embeddings is None:
            self.face_embeddings = []
        if self.face_counts is None:
            self.face_counts = {}

class VideoMetadataExtractor(PipelineStage):
    """Extracts video metadata like FPS and frame count."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.video_path is not None and context.video_path.exists()
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            cap = cv2.VideoCapture(str(context.video_path))
            if not cap.isOpened():
                raise RuntimeError(f"Failed to open video file: {context.video_path}")
            
            context.fps = cap.get(cv2.CAP_PROP_FPS)
            context.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            if context.fps <= 0:
                raise RuntimeError(f"Invalid FPS value: {context.fps}")
            
            logger.info(f"Extracted metadata - FPS: {context.fps}, Total frames: {context.total_frames}")
            cap.release()
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to extract video metadata")
            raise

class FaceDetector:
    """Handles face detection and tracking using face_recognition library."""
    
    def __init__(self, min_appearances: int = 3, similarity_threshold: float = 0.6):
        logger.debug("Initializing FaceDetector")
        self.min_appearances = min_appearances
        self.similarity_threshold = similarity_threshold
        logger.debug(f"FaceDetector initialized with min_appearances={min_appearances}, similarity_threshold={similarity_threshold}")
    
    def get_face_embedding(self, frame: np.ndarray, face_location: tuple) -> Optional[np.ndarray]:
        """Generate face embedding using face_recognition."""
        try:
            if frame is None or frame.size == 0:
                logger.warning("Empty frame provided")
                return None
            
            # Convert BGR to RGB (face_recognition expects RGB)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Get face encoding
            face_encoding = face_recognition.face_encodings(rgb_frame, [face_location])[0]
            logger.debug(f"Generated face embedding with shape: {face_encoding.shape}")
            return face_encoding
            
        except Exception as e:
            logger.warning(f"Failed to get face embedding: {str(e)}")
            return None
    
    def compare_faces(self, embedding1: np.ndarray, embedding2: np.ndarray) -> bool:
        """Compare two face embeddings using face_recognition."""
        try:
            if embedding1 is None or embedding2 is None:
                logger.warning("Cannot compare faces: one or both embeddings are None")
                return False
            
            # Calculate face distance and compare with threshold
            face_distance = face_recognition.face_distance([embedding1], embedding2)[0]
            result = face_distance < self.similarity_threshold
            logger.debug(f"Face comparison result: distance={face_distance}, match={result}")
            return result
            
        except Exception as e:
            logger.warning(f"Failed to compare faces: {str(e)}")
            return False
    
    def detect_faces(self, frame: np.ndarray) -> List[tuple]:
        """Detect faces in frame using face_recognition."""
        try:
            if frame is None or frame.size == 0:
                logger.warning("Empty frame provided")
                return []
            
            # Convert BGR to RGB (face_recognition expects RGB)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Detect face locations
            face_locations = face_recognition.face_locations(rgb_frame, model="hog")
            
            if len(face_locations) == 0:
                logger.debug("No faces detected in frame")
            else:
                logger.debug(f"Detected {len(face_locations)} faces in frame")
            
            # Convert face_recognition format (top, right, bottom, left) to OpenCV format (x, y, w, h)
            faces = []
            for top, right, bottom, left in face_locations:
                x = left
                y = top
                w = right - left
                h = bottom - top
                faces.append((x, y, w, h))
            
            return faces, face_locations
            
        except Exception as e:
            logger.warning(f"Face detection failed: {str(e)}")
            return [], []

class SceneDetector(PipelineStage):
    """Detects scene changes and processes faces."""
    
    def __init__(self):
        self.face_detector = FaceDetector()
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        valid = (context.video_path is not None and 
                context.video_path.exists() and 
                context.fps is not None)
        if not valid:
            logger.error("SceneDetector dependencies not met", extra={
                'video_path_exists': context.video_path is not None and context.video_path.exists(),
                'fps_valid': context.fps is not None
            })
        return valid
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            cap = cv2.VideoCapture(str(context.video_path))
            if not cap.isOpened():
                raise RuntimeError(f"Failed to open video file: {context.video_path}")
            
            prev_frame = None
            frame_count = 0
            last_scene_time = 0
            
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                current_time = frame_count / context.fps
                
                if current_time - last_scene_time >= context.min_scene_length:
                    if prev_frame is not None:
                        curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
                        frame_diff = cv2.absdiff(curr_gray, prev_gray)
                        
                        if np.mean(frame_diff) > context.threshold:
                            faces, face_locations = self.face_detector.detect_faces(frame)
                            frame_face_ids = []
                            
                            for i, ((x, y, w, h), face_location) in enumerate(zip(faces, face_locations)):
                                face_img = frame[y:y+h, x:x+w]
                                embedding = self.face_detector.get_face_embedding(frame, face_location)
                                
                                if embedding is None:
                                    continue
                                
                                face_id = -1
                                for i, known_embedding in enumerate(context.face_embeddings):
                                    if self.face_detector.compare_faces(embedding, known_embedding):
                                        face_id = i
                                        context.face_counts[face_id] = context.face_counts.get(face_id, 0) + 1
                                        break
                                
                                if face_id == -1:
                                    face_id = len(context.face_embeddings)
                                    context.face_embeddings.append(embedding)
                                    context.face_counts[face_id] = 1
                                    logger.debug(f"New face detected, assigned ID: {face_id}")
                                
                                frame_face_ids.append(face_id)
                            
                            context.scenes.append((current_time, frame, frame_face_ids))
                            last_scene_time = current_time
                            logger.debug(f"Scene detected at {current_time:.2f}s with face IDs: {frame_face_ids}")
                
                prev_frame = frame.copy()
                frame_count += 1
                
                if frame_count % 100 == 0:
                    logger.debug(f"Processed {frame_count}/{context.total_frames} frames")
            
            cap.release()
            
            logger.info(f"Detected {len(context.scenes)} scenes with {len(context.face_counts)} unique faces")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Scene detection failed")
            raise

class MainSpeakerIdentifier(PipelineStage):
    """Identifies the main speaker based on appearance frequency."""
    
    def __init__(self, main_speaker_threshold: float = 0.10):  # 10% of scenes - chosen based on analysis of typical scene-based face detection patterns
        logger.debug(f"Initializing MainSpeakerIdentifier with threshold: {main_speaker_threshold}")
        self.main_speaker_threshold = main_speaker_threshold
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        valid = (context.face_counts is not None and 
                context.total_frames > 0)
        if not valid:
            logger.error("MainSpeakerIdentifier dependencies not met", extra={
                'face_counts_exists': context.face_counts is not None,
                'total_frames': context.total_frames,
                'face_counts': context.face_counts if context.face_counts is not None else None
            })
        return valid
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            logger.debug("Starting main speaker identification")
            logger.debug(f"Face counts: {context.face_counts}")
            logger.debug(f"Total frames: {context.total_frames}")
            
            if not context.face_counts:
                logger.warning("No faces detected, setting main_speaker_id to None")
                context.main_speaker_id = None
                return context
            
            # Calculate frequency based on number of scenes rather than total frames
            total_scenes = len(context.scenes)
            if total_scenes == 0:
                logger.warning("No scenes detected, setting main_speaker_id to None")
                context.main_speaker_id = None
                return context
            
            max_frequency = 0
            main_speaker = None
            
            for face_id, count in context.face_counts.items():
                frequency = count / total_scenes  # Using scene count since we only detect faces at scene changes
                logger.info(f"Face ID {face_id}: {count} appearances in {total_scenes} scenes, "
                          f"frequency {frequency:.4f} ({frequency*100:.2f}%), threshold {self.main_speaker_threshold*100:.2f}%")
                
                if frequency > max_frequency:
                    max_frequency = frequency
                    main_speaker = face_id
                    logger.info(f"New potential main speaker: ID {face_id} with frequency {frequency:.4f} ({frequency*100:.2f}%)")
            
            # If we found a speaker but their frequency is too low, clear them
            if main_speaker is not None and max_frequency < self.main_speaker_threshold:
                logger.info(f"Best speaker (ID {main_speaker}) frequency {max_frequency:.4f} ({max_frequency*100:.2f}%) "
                          f"below threshold {self.main_speaker_threshold*100:.2f}%, clearing main speaker")
                main_speaker = None
            
            context.main_speaker_id = main_speaker
            logger.info(f"Final main speaker ID: {main_speaker} with frequency {max_frequency:.4f} ({max_frequency*100:.2f}%)")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Main speaker identification failed")
            raise

class ImageAnalyzer:
    """Analyzes images for text content and performs OCR."""
    
    def __init__(self, tesseract_cmd: str = None):
        """Initialize the analyzer with optional Tesseract path configuration."""
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            
        # Verify Tesseract is available
        try:
            pytesseract.get_tesseract_version()
        except Exception as e:
            logger.warning(f"Tesseract not properly configured: {e}")
            logger.warning("OCR functionality will be disabled")
            self.tesseract_available = False
        else:
            self.tesseract_available = True

    def analyze_image_for_text(self, image: np.ndarray) -> Tuple[bool, float]:
        """Analyze an image to determine if it contains significant text."""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Apply Gaussian blur to reduce noise
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # Apply adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                blurred, 
                255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY_INV,
                11,
                2
            )
            
            # Find contours
            contours, _ = cv2.findContours(
                thresh,
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE
            )
            
            if not contours:
                return False, 0.0
            
            # Analyze contours for text-like properties
            height, width = image.shape[:2]
            img_area = height * width
            text_like_contours = 0
            
            for contour in contours:
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = float(w) / h if h != 0 else 0
                area = cv2.contourArea(contour)
                rect_area = w * h
                
                is_text_like = (
                    0.1 < aspect_ratio < 15 and
                    area < img_area * 0.1 and
                    area > 25 and
                    area / rect_area > 0.1
                )
                
                if is_text_like:
                    text_like_contours += 1
            
            # Calculate text score
            text_score = text_like_contours / len(contours)
            is_text_heavy = text_score > 0.4
            
            return is_text_heavy, text_score
            
        except Exception as e:
            logger.warning(f"Image analysis failed: {e}")
            return False, 0.0

    def perform_ocr(self, image: np.ndarray) -> Dict[str, Any]:
        """Perform OCR on the image."""
        if not self.tesseract_available:
            return {'text': '', 'confidence': 0.0}
        
        try:
            # Convert OpenCV image to PIL format
            if len(image.shape) == 2:  # If grayscale
                pil_img = Image.fromarray(image)
            else:  # If color
                pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
            
            # Perform OCR with detailed output
            ocr_data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
            
            # Extract text and confidence scores
            text_blocks = []
            confidence_scores = []
            
            for i in range(len(ocr_data['text'])):
                if int(ocr_data['conf'][i]) > 0:
                    text = ocr_data['text'][i].strip()
                    if text:
                        text_blocks.append(text)
                        confidence_scores.append(float(ocr_data['conf'][i]))
            
            # Calculate average confidence
            avg_confidence = np.mean(confidence_scores) if confidence_scores else 0.0
            
            return {
                'text': ' '.join(text_blocks),
                'confidence': avg_confidence
            }
            
        except Exception as e:
            logger.warning(f"OCR failed: {e}")
            return {'text': '', 'confidence': 0.0}

class OCRProcessor(PipelineStage):
    """Processes images for text content using OCR."""
    
    def __init__(self):
        self.image_analyzer = ImageAnalyzer()
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.scenes is not None and context.enable_ocr
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            if not context.enable_ocr:
                logger.info("OCR processing skipped - not enabled")
                return context
            
            # Process each scene and update screenshots
            for i, (timestamp, frame, face_ids) in enumerate(context.scenes):
                is_text_heavy, text_score = self.image_analyzer.analyze_image_for_text(frame)
                logger.debug(f"Frame at {timestamp:.2f}s: text_heavy={is_text_heavy}, score={text_score:.2f}")
                
                if is_text_heavy:
                    ocr_result = self.image_analyzer.perform_ocr(frame)
                    if ocr_result['text']:
                        # Update the screenshot data with OCR results
                        if i < len(context.screenshots):  # Ensure index is valid
                            context.screenshots[i]['ocr_text'] = ocr_result['text']
                            context.screenshots[i]['ocr_confidence'] = ocr_result['confidence']
                            logger.info(f"OCR extracted text from screenshot at {timestamp:.2f}s "
                                    f"with confidence {ocr_result['confidence']:.2f}%: {ocr_result['text'][:100]}...")
                        else:
                            logger.warning(f"Screenshot index {i} out of range")
            
            # Save updated metadata
            metadata_path = context.output_dir / 'screenshots.json'
            metadata = {
                'main_speaker_id': context.main_speaker_id,
                'face_counts': context.face_counts,
                'screenshots': context.screenshots
            }
            metadata_path.write_text(json.dumps(metadata, indent=2))
            logger.info("Updated screenshots.json with OCR data")
            
            logger.info("OCR processing completed")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("OCR processing failed")
            raise

class ScreenshotGenerator(PipelineStage):
    """Generates and saves screenshots."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        valid = context.scenes is not None
        if not valid:
            logger.error("ScreenshotGenerator dependencies not met", extra={
                'scenes_exists': context.scenes is not None,
                'scenes_count': len(context.scenes) if context.scenes is not None else 0
            })
        return valid
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            screenshots_dir = context.output_dir / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            
            for timestamp, frame, face_ids in context.scenes:
                filename = f"screenshot_{timestamp:.2f}.jpg"
                filepath = screenshots_dir / filename
                
                if not cv2.imwrite(str(filepath), frame):
                    raise RuntimeError(f"Failed to save screenshot to {filepath}")
                
                # Create screenshot data with basic info
                screenshot_data = {
                    'timestamp': str(timedelta(seconds=timestamp)),
                    'path': str(filepath),
                    'face_ids': face_ids,
                    'contains_main_speaker': context.main_speaker_id in face_ids if context.main_speaker_id is not None else False,
                    'ocr_text': '',  # Initialize OCR fields
                    'ocr_confidence': 0.0
                }
                
                context.screenshots.append(screenshot_data)
                logger.debug(f"Saved screenshot: {filepath} with face IDs: {face_ids}")
            
            # Save metadata
            metadata_path = context.output_dir / 'screenshots.json'
            metadata = {
                'main_speaker_id': context.main_speaker_id,
                'face_counts': context.face_counts,
                'screenshots': context.screenshots
            }
            metadata_path.write_text(json.dumps(metadata, indent=2))
            
            logger.info(f"Generated {len(context.screenshots)} screenshots")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Screenshot generation failed")
            raise

class VideoDownloader(PipelineStage):
    """Downloads video for processing."""
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            logger.info(f"Downloading video from: {context.video_url}")
            
            # Extract metadata first
            metadata_handler = VideoMetadataHandler(context.output_dir)
            if not metadata_handler.exists():
                metadata = metadata_handler.extract_from_url(context.video_url)
                metadata_handler.save(metadata)
                
                # Store metadata in context for other stages
                context.video_title = metadata.get('title')
                context.video_id = metadata.get('id')
                context.video_description = metadata.get('description')
                context.video_keywords = metadata.get('tags', [])
            else:
                # Load existing metadata into context
                metadata = metadata_handler.load()
                if metadata:
                    context.video_title = metadata.get('title')
                    context.video_id = metadata.get('id')
                    context.video_description = metadata.get('description')
                    context.video_keywords = metadata.get('tags', [])
            
            logger.info(f"Video title: {context.video_title}")
            
            # Use yt-dlp for downloading
            ydl_opts = {
                'format': 'bestvideo[ext=mp4]',
                'outtmpl': str(context.output_dir / f"{context.video_id}_visual.%(ext)s"),
                'quiet': True,
                'no_warnings': True
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([context.video_url])
            
            context.video_path = context.output_dir / f"{context.video_id}_visual.mp4"
            
            if not context.video_path.exists():
                raise RuntimeError(f"Downloaded video file not found at {context.video_path}")
            
            logger.info(f"Successfully downloaded video to: {context.video_path}")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Video download failed")
            raise

class MetadataSaver(PipelineStage):
    """Saves video metadata to JSON file."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return True
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            metadata_handler = VideoMetadataHandler(context.output_dir)
            
            # Create metadata dictionary from context
            metadata = {
                'title': context.video_title or 'Untitled Video',
                'url': context.video_url,
                'description': context.video_description or '',
                'tags': context.video_keywords or [],
                'id': context.video_id if hasattr(context, 'video_id') else ''
            }
            
            metadata_handler.save(metadata)
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to save metadata")
            raise

class VisualExtractor(ContentExtractor):
    """Manages the visual processing pipeline while maintaining ContentExtractor compatibility."""
    
    def __init__(self, min_scene_length: float = 2.0, threshold: float = 30.0, min_segment_duration: float = 10.0):
        self.min_scene_length = min_scene_length
        self.threshold = threshold
        self.min_segment_duration = min_segment_duration
        
        # Define all pipeline stages
        self.stages = {
            'metadata': [MetadataSaver()],
            'download': [VideoDownloader()],
            'visual': [
                VideoMetadataExtractor(),
                SceneDetector(),
                MainSpeakerIdentifier(),
                ScreenshotGenerator(),
                OCRProcessor()
            ]
        }
    
    def _run_pipeline_stages(self, stages: List[PipelineStage], context: PipelineContext) -> PipelineContext:
        """Run specified pipeline stages."""
        for stage in stages:
            if stage.validate_dependencies(context):
                context = stage.process(context)
            else:
                msg = f"Dependencies not met for {stage.__class__.__name__}"
                logger.error(msg)
                raise RuntimeError(msg)
        return context
    
    def process_with_options(self, video_url: str, output_dir: str, options: ProcessingOptions) -> Dict[str, Any]:
        """Process video with specified options."""
        try:
            logger.debug(f"Processing video with options: key_image_time_stamps={options.key_image_time_stamps}, "
                        f"main_speaker_detection={options.main_speaker_detection}, "
                        f"scene_detection={options.scene_detection}, "
                        f"ocr_extraction={options.ocr_extraction}")
            results = {}
            
            # Initialize context
            context = PipelineContext(
                video_url=video_url,
                output_dir=Path(output_dir),
                min_scene_length=self.min_scene_length,
                threshold=self.threshold,
                min_segment_duration=self.min_segment_duration,
                enable_ocr=options.ocr_extraction
            )
            
            # Run download stage first to get the title
            context = self._run_pipeline_stages(self.stages['download'], context)
            
            # Always save metadata after downloading
            context = self._run_pipeline_stages(self.stages['metadata'], context)
            results['video_title'] = context.video_title or 'Untitled Video'
            results['metadata_path'] = str(context.output_dir / 'video_metadata.json')
            
            # Run visual processing stages only if needed
            needs_visual_processing = (
                options.key_image_time_stamps or 
                options.main_speaker_detection or 
                options.scene_detection or 
                options.ocr_extraction
            )
            
            if needs_visual_processing:
                logger.info("Starting visual processing pipeline")
                
                # Create a list of stages to run based on options
                visual_stages = []
                
                # Always need metadata extractor first
                visual_stages.append(VideoMetadataExtractor())
                
                # Add scene detector if needed
                if options.scene_detection or options.key_image_time_stamps or options.main_speaker_detection:
                    visual_stages.append(SceneDetector())
                
                # Add main speaker identifier if needed
                if options.main_speaker_detection:
                    visual_stages.append(MainSpeakerIdentifier())
                
                # Add screenshot generator if needed
                if options.key_image_time_stamps:
                    visual_stages.append(ScreenshotGenerator())
                
                # Add OCR processor if needed
                if options.ocr_extraction:
                    visual_stages.append(OCRProcessor())
                
                # Run the selected stages
                for stage in visual_stages:
                    if stage.validate_dependencies(context):
                        context = stage.process(context)
                    else:
                        msg = f"Dependencies not met for {stage.__class__.__name__}"
                        logger.error(msg)
                        raise RuntimeError(msg)
                
                # Add results based on requested options
                if options.key_image_time_stamps and context.screenshots:
                    results['screenshots_metadata'] = str(context.output_dir / 'screenshots.json')
                    results['screenshots_dir'] = str(context.output_dir / "screenshots")
                    logger.info(f"Successfully processed {len(context.screenshots)} screenshots")
                
                if options.main_speaker_detection:
                    results['main_speaker_id'] = context.main_speaker_id
                    results['face_counts'] = context.face_counts
                    logger.info(f"Main speaker detection results - ID: {context.main_speaker_id}, "
                              f"Total faces: {len(context.face_counts)}")
                
                if options.scene_detection and context.scenes:
                    results['scenes_count'] = len(context.scenes)
                    logger.info(f"Scene detection results - Total scenes: {len(context.scenes)}")
            else:
                logger.debug("No visual processing options requested")
            
            return results
            
        except Exception as e:
            logger.exception(f"Failed to process video: {str(e)}")
            raise RuntimeError(f"Failed to process video: {str(e)}")
