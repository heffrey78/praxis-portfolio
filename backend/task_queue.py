from dataclasses import dataclass, asdict
from typing import Dict, Optional, Any
import threading
import queue
import logging
import time
import asyncio

logger = logging.getLogger(__name__)

@dataclass
class TaskStatus:
    id: str
    status: str  # 'pending', 'processing', 'completed', 'failed'
    result: Optional[Dict] = None
    error: Optional[str] = None
    progress: Optional[float] = 0.0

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
        # Create a new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while True:
            try:
                task_id, func, args, kwargs = self.queue.get()
                if task_id in self.tasks:
                    self.tasks[task_id].status = 'processing'
                    try:
                        # Run the task in the event loop if it's a coroutine
                        if asyncio.iscoroutinefunction(func):
                            result = loop.run_until_complete(func(*args, **kwargs))
                        else:
                            result = func(*args, **kwargs)
                            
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
                time.sleep(1)  # Prevent tight loop on error

    def add_task(self, task_id: str, func: callable, *args, **kwargs) -> None:
        """Add a task to the queue."""
        self.tasks[task_id] = TaskStatus(id=task_id, status='pending')
        self.queue.put((task_id, func, args, kwargs))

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