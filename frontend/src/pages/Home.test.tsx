import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import Home from './Home';
import { summarizeVideo } from '../utils/api';

vi.mock('../utils/api', () => ({
  summarizeVideo: vi.fn(),
  fetchContent: vi.fn().mockResolvedValue('Test summary content'),
  fetchChapters: vi.fn().mockResolvedValue([{ title: 'Chapter 1', summary: 'Chapter 1 summary' }])
}));

describe('Home Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(summarizeVideo).mockImplementation(async (_, __, onProgress) => {
      if (onProgress) onProgress(0.5);
      await new Promise(resolve => setTimeout(resolve, 100));
      return {
        id: 'test-123',
        status: 'processing',
        progress: 0.5,
        error: null,
        result: {
          name: 'test_video',
          transcript_path: '/api/download/test_video/transcript.txt',
          summary_path: '/api/download/test_video/summary.txt',
          chapters_path: '/api/download/test_video/chapters.json',
          chapter_summaries_path: '/api/download/test_video/chapter_summaries.json',
          metadata_path: '/api/download/test_video/metadata.json',
          screenshots_metadata: '/api/download/test_video/screenshots.json',
          overview_path: '/api/download/test_video/overview.json'
        }
      };
    });
  });

  it('should show loading indicator and disable form while processing video', async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /enter youtube or webpage url/i });
    await user.type(urlInput, 'https://youtube.com/test');
    
    const submitButton = screen.getByRole('button', { name: /submit url/i });
    await user.click(submitButton);
    
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
    expect(urlInput).toBeDisabled();
    expect(submitButton).toBeDisabled();
  });

  it('should show YouTube indicator for YouTube URLs', async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /enter youtube or webpage url/i });
    await user.type(urlInput, 'https://youtube.com/watch?v=test');
    
    expect(screen.getByText('YouTube Video')).toBeInTheDocument();
    expect(screen.getByText('Visual Analysis')).toBeInTheDocument();
    expect(screen.getByLabelText('Whisper Model')).toBeInTheDocument();
  });

  it('should show web content indicator for web URLs', async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /enter youtube or webpage url/i });
    await user.type(urlInput, 'https://example.com/article');
    
    expect(screen.getByText('Web Content')).toBeInTheDocument();
    expect(screen.queryByText('Visual Analysis')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Whisper Model')).not.toBeInTheDocument();
  });

  it('should show invalid URL indicator for invalid URLs', async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /enter youtube or webpage url/i });
    await user.type(urlInput, 'not-a-url');
    
    expect(screen.getByText('Invalid URL')).toBeInTheDocument();
  });

  it('should prevent submission of invalid URLs', async () => {
    vi.clearAllMocks(); // Reset mocks specifically for this test
    const user = userEvent.setup();
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /enter youtube or webpage url/i });
    await user.type(urlInput, 'not-a-url');
    
    const submitButton = screen.getByRole('button', { name: /submit url/i });
    await user.click(submitButton);
    
    expect(screen.getByText('Invalid URL provided')).toBeInTheDocument();
    expect(vi.mocked(summarizeVideo)).not.toHaveBeenCalled();
  });
}); 