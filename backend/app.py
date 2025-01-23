from pathlib import Path
from flask import Flask, request, jsonify, make_response, send_file, send_from_directory, after_this_request
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
import os
import sys
import tempfile
import logging
import json
import shutil
import uuid
from dataclasses import dataclass, asdict
from typing import Dict, Optional
from avct.processors.video_processor import VideoProcessor
from avct.processors.audio_processor import AudioProcessor
from avct.processors.embeddings_processor import EmbeddingsProcessor
from avct.core.ai_client import OpenAIClient, OllamaClient
from avct.utils.pdf_generator import PDFGenerator
from task_queue import TaskQueue, Task, TaskStatus
from avct.processors.summarization import QAGenerator
from avct.core.pipeline import PipelineContext
from avct.utils.url_utils import sanitize_url
from avct.processors.web_processor import WebProcessor

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('debug.log', mode='w')
    ]
)

# Set third-party loggers to higher level
logging.getLogger('numba').setLevel(logging.WARNING)
logging.getLogger('urllib3').setLevel(logging.WARNING)
logging.getLogger('whisper').setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Add parent directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Create downloads directory
DOWNLOADS_DIR = os.path.join(os.path.dirname(__file__), 'downloads')
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

app = Flask(__name__)
CORS(app, 
     origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"],
     allow_headers=["Content-Type"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
     supports_credentials=True)

# Initialize task queue
task_queue = TaskQueue(max_workers=3)

# Initialize embeddings processor
embeddings_processor = EmbeddingsProcessor()

def create_download_directory(filename: str) -> str:
    dirname = os.path.splitext(filename)[0]
    dirpath = os.path.join(DOWNLOADS_DIR, dirname)
    os.makedirs(dirpath, exist_ok=True)
    logger.debug(f"Created download directory: {dirpath}")
    return dirpath

def get_download_url(filepath: str) -> str:
    if not filepath:
        return None
    relpath = os.path.relpath(filepath, DOWNLOADS_DIR)
    relpath = relpath.replace('..', '').replace('\\', '/').lstrip('/')
    return f"/api/download/{relpath}"

def process_video_task(task: Task) -> dict:
    """Process video task function for the task queue."""
    try:
        # Extract parameters from task
        video_url = task.params['video_url']
        output_dir = task.params['output_dir']
        processor = task.params['processor']
        options = task.params['options']
        
        # Process the video
        result = processor.process_video(video_url, output_dir, options)
        
        # Generate embeddings if embeddings processor is initialized
        if embeddings_processor:
            try:
                logger.info(f"Generating embeddings for {output_dir}")
                embeddings_processor.process_folder(Path(output_dir))
                logger.info("Successfully generated embeddings")
            except Exception as e:
                logger.error(f"Failed to generate embeddings: {str(e)}")
        
        # Convert file paths to download URLs
        download_urls = {
            'name': os.path.basename(output_dir)
        }
        
        for key, value in result.items():
            if isinstance(value, str) and os.path.exists(value):
                filename = os.path.basename(value)
                download_urls[key] = f"/api/download/{os.path.basename(output_dir)}/{filename}"
            else:
                download_urls[key] = value
        
        return download_urls
        
    except Exception as e:
        logger.exception("Video processing failed")
        raise

@app.route('/api/youtube/process', methods=['POST'])
def process_youtube():
    """Start asynchronous video processing and return task ID."""
    try:
        if not request.form:
            return jsonify({'error': 'No form data provided'}), 400
            
        video_url = request.form.get('url')
        if not video_url:
            return jsonify({'error': 'AudioVideo Compression Toolkit URL is required'}), 400
            
        options = json.loads(request.form.get('options', '{}'))
        logger.info(f"Received processing options: {options}")
        
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            return jsonify({'error': 'OpenAI API key not configured'}), 500
        
        # Get selected models from options
        whisper_model = options.pop('whisper_model', 'tiny')
        selected_model = options.pop('model', 'gpt-4o')
        logger.debug(f"Using models - Whisper: {whisper_model}, LLM: {selected_model}")
        
        processor = VideoProcessor(openai_api_key=openai_api_key, model=selected_model, whisper_model=whisper_model)
        
        # Create a unique directory for this download
        video_id, video_title = processor.get_video_id(video_url)
        output_dir = create_download_directory(video_id)
        logger.info(f"Processing in directory: {output_dir}")
        
        # Create task and start processing
        task_id = str(uuid.uuid4())
        task_queue.add_task(
            task_id,
            process_video_task,
            Task(
                task_type='youtube',
                params={
                    'video_url': video_url,
                    'output_dir': output_dir,
                    'processor': processor,
                    'options': options
                }
            )
        )
        
        return jsonify({'task_id': task_id})
            
    except Exception as e:
        logger.exception("Request processing failed")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id):
    print(f"\nGetting status for task: {task_id}")
    task = task_queue.get_task_status(task_id)
    print(f"Task status: {task}")
    
    if task is None:
        print(f"Task {task_id} not found")
        return jsonify({'error': 'Task not found'}), 404
        
    # Handle both dictionary and object responses
    if isinstance(task, dict):
        return jsonify(task)
    else:
        response = {
            'id': task_id,
            'status': task.status,
            'progress': task.progress,
            'error': task.error,
            'result': task.result
        }
        print(f"Sending response: {response}")
        return jsonify(response)

@app.route('/api/models', methods=['GET'])
def get_models():
    """Get available AI models from both OpenAI and Ollama."""
    try:
        models = []
        
        # Add Whisper models
        whisper_models = [
            {'id': 'tiny', 'name': 'Whisper Tiny', 'provider': 'whisper'},
            {'id': 'base', 'name': 'Whisper Base', 'provider': 'whisper'},
            {'id': 'small', 'name': 'Whisper Small', 'provider': 'whisper'},
            {'id': 'medium', 'name': 'Whisper Medium', 'provider': 'whisper'},
            {'id': 'large', 'name': 'Whisper Large', 'provider': 'whisper'}
        ]
        models.extend(whisper_models)

        # Get OpenAI models if API key is configured
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if openai_api_key:
            try:
                openai_client = OpenAIClient(api_key=openai_api_key)
                openai_models = openai_client.get_models()
                # Add provider info to each model
                for model in openai_models:
                    model['provider'] = 'openai'
                models.extend(openai_models)
            except Exception as e:
                logger.error(f"Failed to get OpenAI models: {str(e)}")
        
        # Get Ollama models
        try:
            ollama_client = OllamaClient()
            ollama_models = ollama_client.get_models()
            # Add provider info to each model
            for model in ollama_models:
                model['provider'] = 'ollama'
            models.extend(ollama_models)
        except Exception as e:
            logger.error(f"Failed to get Ollama models: {str(e)}")
        
        if not models:
            return jsonify({'error': 'No AI models available'}), 500
            
        return jsonify(models)
        
    except Exception as e:
        logger.error(f"Failed to get models: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/download/<path:filename>')
def download_file(filename):
    """Endpoint for downloading files."""
    try:
        # Normalize the path and remove any parent directory references
        filename = filename.replace('..', '').replace('\\', '/').lstrip('/')
        filepath = os.path.join(DOWNLOADS_DIR, filename)
        
        if not os.path.exists(filepath):
            logger.error(f"File not found: {filepath}")
            return jsonify({'error': 'File not found'}), 404
            
        if os.path.isdir(filepath):
            logger.error(f"Path is a directory: {filepath}")
            return jsonify({'error': 'Cannot download a directory'}), 400
            
        # Let Flask-CORS handle the CORS headers
        return send_file(filepath)
    except Exception as e:
        logger.exception(f"Download failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/processed', methods=['GET'])
def list_processed():
    """List all processed folders and their content."""
    try:
        processed = []
        for dirname in os.listdir(DOWNLOADS_DIR):
            dirpath = os.path.join(DOWNLOADS_DIR, dirname)
            if os.path.isdir(dirpath):
                files = {}
                metadata = {}
                latest_mod_time = 0
                
                # Check for metadata file
                metadata_path = os.path.join(dirpath, 'video_metadata.json')
                if os.path.exists(metadata_path):
                    with open(metadata_path, 'r') as f:
                        metadata = json.load(f)
                
                for filename in os.listdir(dirpath):
                    filepath = os.path.join(dirpath, filename)
                    if os.path.isfile(filepath):
                        # Update latest modification time
                        mod_time = os.path.getmtime(filepath)
                        latest_mod_time = max(latest_mod_time, mod_time)
                        
                        # Map files to their types based on exact filenames
                        if filename == 'transcript.txt':
                            files['transcript_path'] = f"/api/download/{dirname}/{filename}"
                        elif filename == 'transcript_summary.txt':
                            files['summary_path'] = f"/api/download/{dirname}/{filename}"
                        elif filename == 'chapters.json':
                            files['chapters_path'] = f"/api/download/{dirname}/{filename}"
                        elif filename == 'chapter_summaries.json':
                            files['chapter_summaries_path'] = f"/api/download/{dirname}/{filename}"
                        elif filename == 'video_metadata.json':
                            files['metadata_path'] = f"/api/download/{dirname}/{filename}"
                        elif filename == 'screenshots.json':
                            files['screenshots_metadata'] = f"/api/download/{dirname}/{filename}"
                
                if files:  # Only include directories that have processed files
                    processed.append({
                        'name': dirname,
                        'files': files,
                        'title': metadata.get('title', dirname),  # Use dirname as fallback
                        'lastModified': latest_mod_time * 1000  # Convert to milliseconds for JS
                    })
        
        # Sort by last modified time, most recent first
        processed.sort(key=lambda x: x['lastModified'], reverse=True)
        return jsonify(processed)
    except Exception as e:
        logger.exception(f"Failed to list processed folders: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/audio/process', methods=['POST'])
def process_audio():
    """Process audio files with specified options."""
    try:
        if 'audio_file' not in request.files:
            logger.error("No audio file provided")
            return jsonify({'error': 'No audio file provided'}), 400
            
        audio_file = request.files['audio_file']
        if audio_file.filename == '':
            logger.error("No selected file")
            return jsonify({'error': 'No selected file'}), 400
            
        options = json.loads(request.form.get('options', '{}'))
        logger.debug(f"Processing audio file with options: {options}")
        
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            logger.error("OpenAI API key not configured")
            return jsonify({'error': 'OpenAI API key not configured'}), 500
        
        # Get selected models from options
        whisper_model = options.pop('whisper_model', 'tiny')
        selected_model = options.pop('model', 'gpt-4o')
        logger.debug(f"Using models - Whisper: {whisper_model}, LLM: {selected_model}")
        
        # Create a unique directory for this audio file
        filename = secure_filename(audio_file.filename)
        output_dir = create_download_directory(os.path.splitext(filename)[0])
        filepath = os.path.join(output_dir, filename)
        
        try:
            # Save the file with proper IO handling
            audio_file.save(filepath)
            
            if not os.path.exists(filepath):
                raise IOError(f"Failed to save file to {filepath}")
                
            logger.debug(f"Successfully saved audio file to {filepath}")
            
        except (IOError, OSError) as e:
            logger.exception(f"Failed to save audio file: {str(e)}")
            return jsonify({'error': f'Failed to save audio file: {str(e)}'}), 500
        
        try:
            processor = AudioProcessor(openai_api_key=openai_api_key, model=selected_model, whisper_model=whisper_model)
            
            result = processor.process_audio(
                audio_path=filepath,
                output_dir=output_dir,
                options=options
            )
            
            # Get directory name relative to DOWNLOADS_DIR
            rel_dir = os.path.relpath(output_dir, DOWNLOADS_DIR)
            logger.info(f"Using directory name for chat: {rel_dir}")
            
            # Convert file paths to download URLs and add directory name
            download_urls = {
                'name': rel_dir  # Add the directory name to the result
            }
            for key, value in result.items():
                if isinstance(value, str) and os.path.exists(value):
                    download_urls[key] = get_download_url(value)
                else:
                    download_urls[key] = value
            
            return jsonify(download_urls)
            
        except Exception as e:
            logger.exception(f"Audio processing error: {str(e)}")
            # Clean up the saved file if processing fails
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    logger.debug(f"Cleaned up audio file {filepath} after processing failure")
            except OSError as cleanup_error:
                logger.error(f"Failed to clean up audio file: {str(cleanup_error)}")
            raise
            
    except Exception as e:
        logger.exception(f"Audio processing failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/processed/<path:folder_name>', methods=['DELETE', 'OPTIONS'])
def delete_processed_folder(folder_name):
    """Delete a processed folder and its contents."""
    if request.method == 'OPTIONS':
        return make_response(jsonify({"status": "ok"}), 200)
        
    try:
        # Normalize the path and remove any parent directory references
        folder_name = folder_name.replace('..', '').replace('\\', '/').lstrip('/')
        folder_path = os.path.join(DOWNLOADS_DIR, folder_name)
        
        if not os.path.exists(folder_path):
            logger.error(f"Folder not found: {folder_path}")
            return jsonify({'error': 'Folder not found'}), 404
            
        if not os.path.isdir(folder_path):
            logger.error(f"Path is not a directory: {folder_path}")
            return jsonify({'error': 'Path is not a directory'}), 400
            
        # Delete the directory and all its contents
        shutil.rmtree(folder_path)
        logger.info(f"Successfully deleted folder: {folder_path}")
        
        return jsonify({'message': 'Folder deleted successfully'})
    except Exception as e:
        logger.exception(f"Failed to delete folder: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/test', methods=['GET', 'OPTIONS'])
def test_connection():
    """Test endpoint to verify backend connectivity."""
    if request.method == 'OPTIONS':
        return make_response(jsonify({"status": "ok"}), 200)
    
    return jsonify({
        'status': 'ok',
        'message': 'Backend is running'
    })

@app.route('/api/chat', methods=['POST'])
def chat():
    """Process a chat query using RAG."""
    try:            
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        query = data.get('query')
        folder_path = data.get('folder_path')
        history = data.get('history', [])
        
        if not query or not folder_path:
            logger.error("Missing query or folder_path in chat request")
            return jsonify({'error': 'Query and folder path are required'}), 400
            
        folder_path = os.path.join(DOWNLOADS_DIR, folder_path.lstrip('/'))
        logger.info(f"Looking for content in folder: {folder_path}")
        
        if not os.path.exists(folder_path):
            logger.error(f"Content folder not found: {folder_path}")
            return jsonify({'error': 'Content not found'}), 404
            
        # Check if embeddings exist
        embeddings_path = os.path.join(folder_path, 'embeddings')
        if not os.path.exists(embeddings_path):
            logger.error(f"Embeddings not found for {folder_path}")
            # Try to generate embeddings
            try:
                logger.info("Attempting to generate embeddings...")
                embeddings_processor.process_folder(Path(folder_path))
                logger.info("Successfully generated embeddings")
            except Exception as e:
                logger.error(f"Failed to generate embeddings: {str(e)}")
                return jsonify({'error': 'Failed to generate embeddings for chat. Please try processing the video again.'}), 500
            
        # Get relevant chunks
        relevant_chunks = embeddings_processor.retrieve_relevant_chunks(
            query=query,
            folder_path=Path(folder_path)
        )
        
        if not relevant_chunks:
            return jsonify({
                "response": "I don't have enough context to answer that question.",
                "citations": []
            })
        
        # Format context for the AI
        context = "\n\n".join(f"Content: {chunk['chunk']}" for chunk in relevant_chunks)
        
        # Format chat history
        formatted_history = []
        for msg in history:
            formatted_history.extend([
                {"role": "user", "content": msg["user"]},
                {"role": "assistant", "content": msg["assistant"]}
            ])
        
        # Create prompt
        system_prompt = """You are a helpful assistant answering questions about video content. 
        Use the provided context to answer questions accurately and concisely.
        Do not include timestamps in your main response - they will be automatically added as citations.
        Focus on providing clear, direct answers.
        If you're not sure about something, say so.
        The system will automatically add citations with timestamps to your response."""
        
        user_prompt = f"""Context:\n{context}\n\nQuestion: {query}

Important: Do not include timestamps in your response - they will be added automatically as citations."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            *formatted_history,
            {"role": "user", "content": user_prompt}
        ]
        
        # Get AI response using the configured client
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            return jsonify({'error': 'OpenAI API key not configured'}), 500
            
        ai_client = OpenAIClient(api_key=openai_api_key)
        response = ai_client.chat(messages=messages)
        
        return jsonify({
            "response": response["content"],
            "citations": [
                {
                    "text": chunk["chunk"],
                    "timestamp": chunk["metadata"].get("timestamp", ""),
                    "similarity": chunk["similarity"]
                }
                for chunk in relevant_chunks
            ]
        })
        
    except Exception as e:
        logger.exception(f"Chat processing failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-embeddings/<path:folder_name>', methods=['POST', 'OPTIONS'])
def generate_embeddings(folder_name):
    """Generate embeddings for a processed folder."""
    if request.method == 'OPTIONS':
        return make_response(jsonify({"status": "ok"}), 200)
        
    try:
        folder_path = os.path.join(DOWNLOADS_DIR, folder_name.lstrip('/'))
        logger.info(f"Generating embeddings for folder: {folder_path}")
        
        if not os.path.exists(folder_path):
            logger.error(f"Folder not found for embeddings generation: {folder_path}")
            return jsonify({'error': 'Folder not found'}), 404
            
        result = embeddings_processor.process_folder(Path(folder_path))
        logger.info(f"Successfully generated embeddings for folder: {folder_path}")
        return jsonify(result)
        
    except Exception as e:
        logger.exception(f"Failed to generate embeddings: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/download/<path:folder_name>/combined.pdf', methods=['GET'])
def generate_combined_pdf(folder_name):
    """Generate a combined PDF of all processed content."""
    try:
        # Normalize the path and remove any parent directory references
        folder_name = folder_name.replace('..', '').replace('\\', '/').lstrip('/')
        folder_path = os.path.join(DOWNLOADS_DIR, folder_name)
        
        if not os.path.exists(folder_path):
            logger.error(f"Folder not found: {folder_path}")
            return jsonify({'error': 'Folder not found'}), 404
            
        if not os.path.isdir(folder_path):
            logger.error(f"Path is not a directory: {folder_path}")
            return jsonify({'error': 'Path is not a directory'}), 400
            
        # Create a temporary file for the PDF
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            pdf_path = tmp_file.name
            
        # Generate the PDF
        pdf_generator = PDFGenerator()
        pdf_generator.generate_pdf(Path(folder_path), Path(pdf_path))
        
        # Set up cleanup after request
        @after_this_request
        def cleanup(response):
            try:
                os.remove(pdf_path)
            except Exception as e:
                logger.error(f"Error cleaning up temporary file: {str(e)}")
            return response
        
        # Send the file
        return send_file(
            pdf_path,
            mimetype='application/pdf',
            as_attachment=True,
            download_name='combined_content.pdf'
        )
            
    except Exception as e:
        logger.exception(f"Failed to generate combined PDF: {str(e)}")
        return jsonify({'error': str(e)}), 500

# Clean up completed tasks periodically (you might want to add a cleanup job)
def cleanup_old_tasks():
    """Remove completed tasks older than 1 hour."""
    # Implementation for task cleanup
    pass

@app.route('/api/generate-qa/<path:folder_name>', methods=['POST', 'OPTIONS'])
def generate_qa(folder_name):
    """Generate Q&A pairs for a processed folder."""
    if request.method == 'OPTIONS':
        return make_response(jsonify({"status": "ok"}), 200)
        
    try:
        # Normalize the path and remove any parent directory references
        folder_name = folder_name.replace('..', '').replace('\\', '/').lstrip('/')
        folder_path = os.path.join(DOWNLOADS_DIR, folder_name)
        
        if not os.path.exists(folder_path):
            logger.error(f"Folder not found: {folder_path}")
            return jsonify({'error': 'Folder not found'}), 404
            
        # Load chapters
        chapters_path = os.path.join(folder_path, 'chapters.json')
        if not os.path.exists(chapters_path):
            logger.error(f"Chapters file not found: {chapters_path}")
            return jsonify({'error': 'Chapters not found'}), 404
            
        with open(chapters_path, 'r') as f:
            chapters = json.load(f)
            
        # Initialize context with empty qa_pairs list
        context = PipelineContext(
            output_dir=folder_path,
            chapters=chapters,
            qa_pairs=[]  # Initialize empty list
        )
        
        # Initialize QA generator
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            return jsonify({'error': 'OpenAI API key not configured'}), 500
            
        ai_client = OpenAIClient(api_key=openai_api_key)
        qa_generator = QAGenerator(ai_client=ai_client)
        
        # Generate Q&A pairs
        context = qa_generator.process(context)
        
        # Return the generated Q&A pairs
        qa_path = os.path.join(folder_path, 'qa_pairs.json')
        if os.path.exists(qa_path):
            with open(qa_path, 'r') as f:
                qa_pairs = json.load(f)
            return jsonify(qa_pairs)
        else:
            return jsonify({'error': 'Failed to generate Q&A pairs'}), 500
            
    except Exception as e:
        logger.exception(f"Failed to generate Q&A pairs: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/evaluate-answer', methods=['POST'])
def evaluate_answer():
    """Evaluate a free response answer using LLM."""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        question = data.get('question')
        user_answer = data.get('user_answer')
        expected_answer = data.get('expected_answer')
        
        if not all([question, user_answer, expected_answer]):
            logger.error("Missing required fields in answer evaluation request")
            return jsonify({'error': 'Question, user answer, and expected answer are required'}), 400
            
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            return jsonify({'error': 'OpenAI API key not configured'}), 500
            
        ai_client = OpenAIClient(api_key=openai_api_key)
        
        # Create prompt for evaluation
        messages = [
            {
                "role": "system", 
                "content": """You are a supportive and encouraging teacher evaluating a student's answer. 
                Your goal is to provide constructive feedback that helps the student learn and improve.
                
                For each answer:
                1. Start by acknowledging what the student understood correctly
                2. Point out areas where they could expand their understanding
                3. Provide specific examples or suggestions for improvement
                4. Ask a thought-provoking follow-up question to encourage deeper thinking
                
                Return your evaluation as a JSON object with:
                - score (0-100)
                - feedback (your encouraging, teacher-like feedback)
                - is_correct (boolean, true if score >= 70)
                
                Keep your tone supportive and focus on growth rather than just pointing out mistakes."""
            },
            {
                "role": "user", 
                "content": f"""Question: {question}
                Expected Answer: {expected_answer}
                User's Answer: {user_answer}
                
                Evaluate the answer and return a JSON response."""
            }
        ]
        
        response = ai_client.chat(
            messages=messages,
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                evaluation = json.loads(response["content"])
                return jsonify(evaluation)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse evaluation JSON: {str(e)}")
                return jsonify({'error': 'Failed to parse evaluation'}), 500
        else:
            return jsonify({'error': 'No evaluation generated'}), 500
            
    except Exception as e:
        logger.exception(f"Answer evaluation failed: {str(e)}")
        return jsonify({'error': str(e)}), 500

def process_scrape_task(task: Task) -> dict:
    """Process scrape task function for the task queue."""
    try:
        # Extract parameters from task
        url = task.params['url']
        output_dir = task.params['output_dir']
        options = task.params.get('options', {})
        
        # Initialize processor
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            raise ValueError("OpenAI API key not configured")
            
        processor = WebProcessor(openai_api_key=openai_api_key)
        results = processor.process_url(url, output_dir, options)
        
        # Convert file paths to download URLs
        download_urls = {
            'name': os.path.basename(output_dir)
        }
        
        for key, value in results.items():
            if isinstance(value, str) and os.path.exists(value):
                # Get path relative to downloads directory
                rel_path = os.path.relpath(value, DOWNLOADS_DIR)
                download_urls[key] = f"/api/download/{rel_path}"
            else:
                download_urls[key] = value
        
        return download_urls
        
    except Exception as e:
        logger.exception(f"Scrape task {task.id} failed")
        raise

@app.route('/api/scrape', methods=['POST'])
def scrape_url():
    """Start asynchronous web scraping and return task ID."""
    try:
        if not request.form:
            return jsonify({'error': 'No form data provided'}), 400
            
        url = request.form.get('url')
        if not url:
            return jsonify({'error': 'URL is required'}), 400
            
        options = json.loads(request.form.get('options', '{}'))
        logger.info(f"Received scraping options: {options}")
        
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            return jsonify({'error': 'OpenAI API key not configured'}), 500
        
        # Create directory name from URL like the CLI does
        dirname = sanitize_url(url)
        output_dir = os.path.join(DOWNLOADS_DIR, dirname)
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Processing in directory: {output_dir}")
        
        # Create task ID and add task to queue
        task_id = str(uuid.uuid4())
        task_queue.add_task(
            task_id,
            process_scrape_task,  # Use the standalone function instead of the instance method
            Task(
                task_type='scrape',
                params={
                    'url': url,
                    'output_dir': output_dir,
                    'options': options
                }
            )
        )
        
        return jsonify({'task_id': task_id}), 202
            
    except Exception as e:
        logger.exception("Request processing failed")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Enable full error logging
    app.logger.setLevel(logging.DEBUG)
    for handler in app.logger.handlers:
        handler.setLevel(logging.DEBUG)
    
    # Disable reloader to prevent issues with Whisper model loading
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=8888)
