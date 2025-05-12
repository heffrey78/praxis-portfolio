import { describe, it, expect, vi, beforeEach } from 'vitest';
import { summarizeVideo } from './api';
import axios from 'axios';
import type { ProcessingOptions, URLType } from '../types';

vi.mock('axios');

describe('API Utilities', () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it('makes API call with correct form data', async () => {
    const mockTaskResponse = {
      data: {
        task_id: 'test-123'
      }
    };

    const mockPollResponse = {
      data: {
        id: 'test-123',
        status: 'completed',
        progress: 1.0,
        result: {
          name: 'test_video',
          transcript_path: '/api/download/test_video/transcript.txt'
        },
        error: null
      }
    };

    // Mock the initial task creation
    vi.mocked(axios.post).mockResolvedValueOnce(mockTaskResponse);
    
    // Mock the task polling
    vi.mocked(axios.get).mockResolvedValueOnce(mockPollResponse);

    const url = 'https://youtube.com/watch?v=test';
    const options: ProcessingOptions = {
      whisper_model: 'base',
      model: 'gpt-4o',
      transcriptSummary: true,
      chapters: true,
      chapterSummary: true,
      overwrite: false,
      qaGeneration: true,
      keyImageTimeStamps: true,
      mainSpeakerDetection: true,
      ocrText: true,
      overview: true,
      urlType: 'youtube' as URLType
    };

    const result = await summarizeVideo(url, options);
    expect(result).toEqual(mockPollResponse.data);
    
    // Verify the initial API call
    expect(axios.post).toHaveBeenCalledTimes(1);
    const [actualUrl, actualFormData] = vi.mocked(axios.post).mock.calls[0];
    expect(actualUrl).toContain('/api/youtube/process');
    expect(actualFormData).toBeInstanceOf(FormData);
    
    // Verify the polling call
    expect(axios.get).toHaveBeenCalledTimes(1);
    const expectedApiUrl =
      import.meta.env.VITE_API_URL || "http://localhost:8080";
    expect(axios.get).toHaveBeenCalledWith(
      `${expectedApiUrl}/api/tasks/test-123`
    );
  });
}); 