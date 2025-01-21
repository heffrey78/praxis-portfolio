import { describe, it, expect, beforeAll, afterAll, afterEach } from 'vitest';
import { server } from '../mocks/server';
import { summarizeVideo } from './api';
import type { ProcessingOptions } from '../types';
import { http, HttpResponse } from 'msw';

const API_URL = 'http://localhost:8888';

beforeAll(() => server.listen());
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

describe('API Utilities', () => {
  it('makes API call with correct form data', async () => {
    const url = 'https://youtube.com/watch?v=test';
    const options: ProcessingOptions = {
      whisper_model: 'base',
      model: 'gpt-4o',
      maxLength: 500,
      temperature: 0.7,
      transcriptSummary: true,
      chapters: true,
      chapterSummary: true,
      overwrite: false,
      language: 'en',
      prompt: '',
      format: 'text'
    };

    // First, mock the initial task creation
    server.use(
      http.post(`${API_URL}/api/youtube/process`, async ({ request }) => {
        const formData = await request.formData();
        const videoUrl = formData.get('video_url');
        const parsedOptions = JSON.parse(formData.get('options') as string);

        // Verify form data
        expect(videoUrl).toBe(url);
        expect(parsedOptions).toEqual(options);

        return HttpResponse.json({ task_id: 'test-task-123' }, { status: 200 });
      })
    );

    // Then, mock the task status endpoint
    server.use(
      http.get(`${API_URL}/api/tasks/test-task-123`, () => {
        return HttpResponse.json({
          id: 'test-task-123',
          status: 'completed',
          progress: 1.0,
          result: {
            name: 'test_video',
            transcript_path: '/api/download/test_video/transcript.txt',
            summary_path: '/api/download/test_video/transcript_summary.txt',
            chapters_path: '/api/download/test_video/chapters.json',
            chapter_summaries_path: '/api/download/test_video/chapter_summaries.json',
            metadata_path: '/api/download/test_video/video_metadata.json',
            screenshots_metadata: '/api/download/test_video/screenshots.json'
          },
          error: null
        });
      })
    );

    const result = await summarizeVideo(url, options);
    expect(result).toBeDefined();
    expect(result.id).toBe('test-task-123');
    expect(result.status).toBe('completed');
    expect(result.progress).toBe(1.0);
    expect(result.error).toBeNull();
    expect(result.result).toBeDefined();
    expect(result.result.transcript_path).toBe('/api/download/test_video/transcript.txt');
  });

  it('handles network errors gracefully', async () => {
    const url = 'invalid-url';
    const options: ProcessingOptions = {
      whisper_model: 'base',
      model: 'gpt-4o',
      maxLength: 500,
      temperature: 0.7,
      transcriptSummary: true,
      chapters: true,
      chapterSummary: true,
      overwrite: false,
      language: 'en',
      prompt: '',
      format: 'text'
    };

    server.use(
      http.post(`${API_URL}/api/youtube/process`, async () => {
        return HttpResponse.json({ error: 'Invalid AudioVideo Compression Toolkit URL' }, { status: 400 });
      })
    );

    await expect(summarizeVideo(url, options)).rejects.toThrow('Invalid AudioVideo Compression Toolkit URL');
  });

  it('handles task polling errors', async () => {
    const url = 'https://youtube.com/watch?v=test';
    const options: ProcessingOptions = {
      whisper_model: 'base',
      model: 'gpt-4o',
      maxLength: 500,
      temperature: 0.7,
      transcriptSummary: true,
      chapters: true,
      chapterSummary: true,
      overwrite: false,
      language: 'en',
      prompt: '',
      format: 'text'
    };

    server.use(
      http.post(`${API_URL}/api/youtube/process`, async () => {
        return HttpResponse.json({ task_id: 'test-task-456' });
      }),
      http.get(`${API_URL}/api/tasks/test-task-456`, () => {
        return HttpResponse.json({
          id: 'test-task-456',
          status: 'failed',
          progress: 0.5,
          error: 'Task failed',
          result: null
        });
      })
    );

    await expect(summarizeVideo(url, options)).rejects.toThrow('Task failed');
  });
}); 