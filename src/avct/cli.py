"""Command line interface for AudioVideo Compression Toolkit video processing."""
import os
import click
import logging
from pathlib import Path
import re
from avct.extractors.audio import AudioDownloader, AudioPipelineContext
from avct.processors.video_processor import VideoProcessor
from avct.core.processing_options import ProcessingOptions
import sys
import requests
import time

from avct.utils.pdf_generator import PDFGenerator
from avct.processors.web_processor import WebProcessor

# Configure constants
DOWNLOADS_DIR = os.path.join('backend', 'downloads')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def extract_video_id(url: str) -> str:
    """Extract video ID from AudioVideo Compression Toolkit URL."""
    patterns = [
        r'(?:v=|\/videos\/|embed\/|youtu.be\/|\/v\/|\/e\/|watch\?v%3D|watch\?feature=player_embedded&v=|%2Fvideos%2F|embed%\u200C\u200B2F|youtu.be%2F|%2Fv%2F)([^#\&\?\n]*)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return url  # Return the input if it's already a video ID

@click.group()
def cli():
    pass

@cli.command()
@click.argument('video_url')
@click.option('--output-dir', '-o', default='backend/downloads', help='Output directory for downloaded files')
@click.option('--debug/--no-debug', default=False, help='Enable debug logging')
def download_audio(video_url: str, output_dir: str, debug: bool):
    """Download audio from a AudioVideo Compression Toolkit video using yt-dlp."""
    if debug:
        logger.setLevel(logging.DEBUG)
    
    logger.info(f"Downloading audio from: {video_url}")
    logger.info(f"Output directory: {output_dir}")
    
    try:
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Extract video ID directly
        video_id = extract_video_id(video_url)
        video_dir = os.path.join(output_dir, video_id)
        
        # Initialize context and downloader
        context = AudioPipelineContext(
            source=video_url,
            output_dir=Path(video_dir),
            is_video=True
        )
        
        downloader = AudioDownloader()
        result = downloader.process(context)
        
        logger.info(f"Successfully downloaded audio to: {result.audio_path}")
        
    except Exception as e:
        logger.error(f"Download failed: {str(e)}")
        sys.exit(1)

@cli.command()
@click.argument('video_url')
@click.option('--output-dir', '-o', default='backend/downloads', help='Output directory for processed files')
@click.option('--openai-key', '-k', envvar='OPENAI_API_KEY', help='OpenAI API key')
@click.option('--model', '-m', default='gpt-4o', help='Model to use for processing (gpt-4o, gpt-4, etc)')
@click.option('--whisper-model', '-w', default='tiny', help='Whisper model to use for transcription (tiny, base, small, medium, large)')
@click.option('--transcript/--no-transcript', default=True, help='Generate transcript')
@click.option('--transcript-summary/--no-transcript-summary', default=True, help='Generate transcript summary')
@click.option('--chapters/--no-chapters', default=True, help='Detect chapters')
@click.option('--chapter-summary/--no-chapter-summary', default=True, help='Generate chapter summaries')
@click.option('--qa-generation/--no-qa-generation', default=False, help='Generate Q&A pairs')
@click.option('--key-images/--no-key-images', default=False, help='Extract key images')
@click.option('--overwrite/--no-overwrite', default=False, help='Delete existing results and reprocess everything')
@click.option('--debug/--no-debug', default=False, help='Enable debug logging')
def process_video(video_url, output_dir, openai_key, model, whisper_model, transcript, 
                 transcript_summary, chapters, chapter_summary, qa_generation, key_image_time_stamps, overview, overwrite, debug):
    """Process a AudioVideo Compression Toolkit video with specified options."""
    if debug:
        logger.setLevel(logging.DEBUG)
    
    logger.info(f"Processing video: {video_url}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Options: transcript={transcript}, summary={transcript_summary}, "
               f"chapters={chapters}, chapter_summary={chapter_summary}, "
               f"qa_generation={qa_generation}, key_image_time_stamps={key_image_time_stamps}, "
               f"overview={overview}, overwrite={overwrite}")
    
    try:
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        # Extract video ID directly
        video_id = extract_video_id(video_url)
        video_dir = os.path.join(output_dir, video_id)
        
        # Initialize processor
        processor = VideoProcessor(openai_api_key=openai_key, model=model, whisper_model=whisper_model)
        
        # Create processing options - always include mp3_download=True
        options = ProcessingOptions(
            transcript=transcript,
            transcript_summary=transcript_summary,
            chapters=chapters,
            chapter_summary=chapter_summary,
            qa_generation=qa_generation,
            key_image_time_stamps=key_image_time_stamps,
            mp3_download=True,  # Always download MP3
            overview=True, # Always generate overview
            overwrite=overwrite
        )
        
        # Process the video
        result = processor.process_video(
            video_url=video_url,
            output_dir=video_dir,
            options=vars(options)  # Convert to dict for compatibility
        )
        
        logger.info("Processing completed successfully")
        logger.info(f"Results: {result}")
        
    except Exception as e:
        logger.error(f"Processing failed: {str(e)}")
        sys.exit(1)

@cli.command()
@click.argument('video_url')
@click.option('--output-dir', '-o', default='backend/downloads', help='Directory containing the processed files')
@click.option('--pdf-path', '-p', help='Output PDF file path. Defaults to video_summary.pdf in the output directory')
@click.option('--overwrite/--no-overwrite', default=False, help='Delete existing results and reprocess everything')
def download_pdf(video_url: str, output_dir: str, pdf_path: str | None, overwrite: bool):
    """Generate combined PDF for a processed video."""
    try:
        # Initialize processor just to get video ID
        processor = VideoProcessor(openai_api_key=os.getenv('OPENAI_API_KEY'))
        video_id = processor.get_video_id(video_url)
        folder_name = video_id
        
        logger.info(f"Generating combined PDF for video: {video_url}")
        logger.info(f"Overwrite option is set to: {overwrite}")
        
        # Get the video directory path
        video_dir = Path(output_dir) / folder_name
        
        # Process the video first if overwrite is enabled or directory doesn't exist
        if overwrite or not video_dir.exists():
            logger.info("Processing video content first...")
            processor.process_video(
                video_url=video_url,
                output_dir=str(video_dir),
                options={
                    'transcript': True,
                    'transcriptSummary': True,
                    'chapters': True,
                    'chapterSummary': True,
                    'overwrite': overwrite
                }
            )
        
        if not video_dir.exists():
            raise click.ClickException(f"Video directory not found: {video_dir}")
        
        # If pdf_path not specified, use default in the output directory
        if pdf_path is None:
            pdf_path = str(video_dir / 'video_summary.pdf')
        
        # Generate PDF
        pdf_generator = PDFGenerator()
        pdf_generator.generate_pdf(video_dir, Path(pdf_path))
        logger.info(f"Successfully generated PDF at: {pdf_path}")
            
    except Exception as e:
        logger.exception("Failed to generate PDF")
        raise click.ClickException(str(e))

@cli.command()
@click.argument('url')
@click.option('--debug', is_flag=True, help='Enable debug logging')
@click.option('--transcript-summary', is_flag=True, help='Generate transcript summary')
@click.option('--chapters', is_flag=True, help='Generate chapters')
@click.option('--chapter-summary', is_flag=True, help='Generate chapter summaries')
@click.option('--qa-generation', is_flag=True, help='Generate Q&A pairs')
@click.option('--overwrite', is_flag=True, help='Overwrite existing files')
def scrape(url: str, debug: bool, transcript_summary: bool, chapters: bool, chapter_summary: bool, qa_generation: bool, overwrite: bool):
    """Process a web URL and generate summaries."""
    try:
        if debug:
            logger.setLevel(logging.DEBUG)
        logger.info(f"Processing URL: {url}")
        
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            raise ValueError("OpenAI API key not configured")
        
        processor = WebProcessor(openai_api_key=openai_api_key)
        
        options = {
            'transcript_summary': transcript_summary,
            'chapters': chapters,
            'chapter_summary': chapter_summary,
            'qa_generation': qa_generation,
            'overwrite': overwrite
        }
        
        results = processor.process_url(url, DOWNLOADS_DIR, options)
        logger.info(f"Processing complete. Results saved to: {results['transcript_path']}")
        
    except Exception as e:
        logger.error(f"Processing failed: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    cli() 