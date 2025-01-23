from dataclasses import dataclass, asdict
from typing import Dict, Optional, Any, Callable
import threading
import queue
import logging
import time
import asyncio
import uuid
from datetime import datetime
import os
from pathlib import Path

from avct.processors.web_processor import WebProcessor

logger = logging.getLogger(__name__)

# Get downloads directory from environment or use default
DOWNLOADS_DIR = os.getenv('DOWNLOADS_DIR', os.path.join(os.path.dirname(__file__), 'downloads'))
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

@dataclass
class TaskStatus:
    id: str
    status: str  # 'pending', 'processing', 'completed', 'failed'
    result: Optional[Dict] = None
    error: Optional[str] = None
    progress: Optional[float] = 0.0

class Task:
    def __init__(self, task_type: str, params: Dict[str, Any]):
        self.id = str(uuid.uuid4())
        self.type = task_type
        self.params = params
        self.status = 'pending'
        self.progress = 0.0
        self.result = None
        self.error = None
        self.created_at = datetime.now()
        self.updated_at = datetime.now()

class TaskQueue:
    def __init__(self, max_workers: int = 3):
        self.tasks: Dict[str, TaskStatus] = {}
        self.queue = queue.Queue()
        self.max_workers = max_workers
        self.workers = []
        self._start_workers()

    def _start_workers(self):
        """Start worker threads to process tasks."""
        for _ in range(self.max_workers):
            worker = threading.Thread(target=self._worker_loop, daemon=True)
            worker.start()
            self.workers.append(worker)

    def _worker_loop(self):
        """Worker loop to process tasks from the queue."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while True:
            try:
                task_id, func, task = self.queue.get()
                if task_id in self.tasks:
                    self.tasks[task_id].status = 'processing'
                    try:
                        if asyncio.iscoroutinefunction(func):
                            result = loop.run_until_complete(func(task))
                        else:
                            result = func(task)
                            
                        self.tasks[task_id].status = 'completed'
                        self.tasks[task_id].result = result
                        self.tasks[task_id].progress = 1.0
                    except Exception as e:
                        logger.exception(f"Task {task_id} failed")
                        self.tasks[task_id].status = 'failed'
                        self.tasks[task_id].error = str(e)
                    finally:
                        self.queue.task_done()
            except Exception as e:
                logger.exception("Worker loop error")
                time.sleep(1)

    def add_task(self, task_id: str, func: Callable, task: Task) -> None:
        """Add a task to the queue."""
        self.tasks[task_id] = TaskStatus(id=task_id, status='pending')
        self.queue.put((task_id, func, task))

    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a task."""
        task = self.tasks.get(task_id)
        return asdict(task) if task else None

    def cleanup_old_tasks(self, max_age: int = 3600):
        """Clean up completed/failed tasks older than max_age seconds."""
        current_time = time.time()
        for task_id in list(self.tasks.keys()):
            task = self.tasks[task_id]
            if task.status in ('completed', 'failed') and hasattr(task, 'timestamp'):
                if current_time - task.timestamp > max_age:
                    del self.tasks[task_id]

    def process_task(self, task: Task):
        try:
            if task.type == 'youtube':
                self._process_youtube_task(task)
            elif task.type == 'scrape':
                self._process_scrape_task(task)
            else:
                raise ValueError(f"Unknown task type: {task.type}")
                
        except Exception as e:
            logger.exception(f"Task {task.id} failed")
            task.status = 'failed'
            task.error = str(e)
            task.updated_at = datetime.now()

    def _process_scrape_task(self, task: Task):
        try:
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