import axios from 'axios';
import type { ProcessingOptions } from '../types';

// Use environment variable for API URL
const API_URL = import.meta.env.VITE_API_URL;
console.log('[API] Using API URL:', API_URL); // Add this to verify the URL

export interface TaskResult {
  name: string;
  transcript_path?: string;
  summary_path?: string;
  chapters_path?: string;
  chapter_summaries_path?: string;
  qa_pairs_path?: string;
  metadata_path?: string;
  screenshots_metadata?: string;
  overview_path?: string;
}

export interface TaskResponse {
  id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  result: TaskResult;
  error: string | null;
}

const POLL_INTERVAL = 5000; // 5 seconds
const MAX_POLL_TIME = 7200000; // 2 hours

async function pollTaskStatus(
  taskId: string,
  onProgress?: (progress: number) => void,
  startTime: number = Date.now()
): Promise<TaskResponse> {
  try {
    const response = await axios.get<TaskResponse>(`${API_URL}/api/tasks/${taskId}`);
    const task = response.data;
    console.log('Task status response:', task);

    // Call progress callback if provided
    if (onProgress) {
      onProgress(task.progress || 0);
    }

    // Check if task is complete or failed
    if (task.status === 'completed' || task.status === 'failed') {
      console.log('Task completed or failed:', task);
      return task;
    }

    // Check if we've exceeded max poll time
    if (Date.now() - startTime > MAX_POLL_TIME) {
      throw new Error('Processing timeout exceeded');
    }

    // Wait before polling again
    await new Promise(resolve => setTimeout(resolve, POLL_INTERVAL));

    // Recursively poll until complete
    return pollTaskStatus(taskId, onProgress, startTime);
  } catch (error) {
    if (axios.isAxiosError(error)) {
      console.error('Task status error:', error.response?.data);
      throw new Error(error.response?.data?.error || 'Failed to check task status');
    }
    throw error;
  }
}

export async function summarizeVideo(
  url: string,
  options: ProcessingOptions,
  onProgress?: (progress: number) => void
): Promise<TaskResponse> {
  try {
    const formData = new FormData();
    formData.append('url', url);
    formData.append('options', JSON.stringify(options));

    const endpoint = options.urlType === 'youtube' ? 'youtube/process' : 'scrape';
    const response = await axios.post<{ task_id: string }>(
      `${API_URL}/api/${endpoint}`,
      formData
    );

    const taskId = response.data.task_id;
    return pollTaskStatus(taskId, onProgress);
  } catch (error) {
    if (axios.isAxiosError(error)) {
      throw new Error(error.response?.data?.error || `Failed to process ${options.urlType} content`);
    }
    throw error;
  }
}

export async function getModels(): Promise<string[]> {
  try {
    const response = await axios.get<string[]>(`${API_URL}/api/models`);
    return response.data;
  } catch (error) {
    console.error('Failed to fetch models:', error);
    return [];
  }
}

export async function fetchContent(path: string): Promise<any> {
  const url = `${API_URL}${path}`;
  console.log('[API] Fetching content from:', url); // Add this to debug URLs
  try {
    const response = await axios.get(url);
    return response.data;
  } catch (error) {
    console.error('[API] Error fetching content:', error);
    throw error;
  }
}

export async function fetchChapters(path: string): Promise<Array<{ title: string; summary: string }>> {
  console.log('Fetching chapters from:', `${API_URL}${path}`);
  const response = await axios.get<Array<{ title: string; summary: string }>>(`${API_URL}${path}`);
  console.log('Chapters response:', response.data);
  return response.data;
} 