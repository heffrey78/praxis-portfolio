import { useState } from 'react';
import { TextField, Button, CircularProgress, Typography, InputAdornment } from '@mui/material';
import { summarizeVideo } from '../utils/api';
import ProcessingOptions from '../components/ProcessingOptions';
import URLTypeIndicator from '../components/URLTypeIndicator';
import { useNavigate } from 'react-router-dom';
import type { ProcessingOptions as ProcessingOptionsType, URLType } from '../types';
import { detectURLType } from '../utils/urlUtils';

interface UIOptions {
  [key: string]: boolean;
}

export default function Home() {
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [urlType, setUrlType] = useState<URLType>('youtube');
  const [uiOptions, setUiOptions] = useState<UIOptions>({
    transcriptSummary: true,
    chapters: true,
    chapterSummary: true,
    qaGeneration: true,
    overwrite: false,
    keyImageTimeStamps: false,
    mainSpeakerDetection: false,
    ocrText: false,
    overview: true
  });
  const [whisperModel, setWhisperModel] = useState('tiny');
  const [languageModel, setLanguageModel] = useState('gpt-4o');
  
  const navigate = useNavigate();

  const handleOptionChange = (optionId: string, value: boolean) => {
    setUiOptions(prev => ({
      ...prev,
      [optionId]: value
    }));
  };

  const handleUrlChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newUrl = e.target.value;
    setUrl(newUrl);
    if (newUrl) {
      setUrlType(detectURLType(newUrl));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url) return;

    setLoading(true);
    setError(null);
    setProgress(0);

    try {
      const urlType = detectURLType(url);
      if (urlType === 'invalid') {
        throw new Error('Invalid URL provided');
      }

      const options: ProcessingOptionsType = {
        urlType,
        transcriptSummary: uiOptions.transcriptSummary,
        chapters: uiOptions.chapters,
        chapterSummary: uiOptions.chapterSummary,
        qaGeneration: uiOptions.qaGeneration,
        overwrite: uiOptions.overwrite,
        keyImageTimeStamps: uiOptions.keyImageTimeStamps,
        mainSpeakerDetection: uiOptions.mainSpeakerDetection,
        ocrText: uiOptions.ocrText,
        overview: uiOptions.overview,
        whisper_model: whisperModel,
        model: languageModel
      };

      const result = await summarizeVideo(url, options, (progress) => {
        setProgress(progress);
      });

      // Validate result before navigation
      const dirName = result.result?.name;
      if (!dirName) {
        throw new Error('No directory name returned from video processing');
      }

      // Extract video ID and navigate
      const videoId = dirName;

      navigate(`/result/${videoId}`, { 
        state: { 
          files: result.result,
          folder: {
            name: dirName,
            lastModified: new Date().toISOString()
          }
        }
      });
    } catch (err) {
      console.error('Error processing video:', err);
      setError(err instanceof Error ? err.message : 'Failed to process video');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="container max-w-3xl mx-auto py-8">
      <div className="bg-white rounded-lg shadow-md p-8">
        <Typography variant="h4" component="h1" gutterBottom>
          AudioVideo Compression Toolkit
        </Typography>
        
        <form onSubmit={handleSubmit} className="space-y-6">
          <TextField
            fullWidth
            label="Enter YouTube or webpage URL"
            placeholder="https://youtube.com/watch?v=... or https://example.com/article"
            value={url}
            onChange={handleUrlChange}
            error={!!error}
            helperText={error || ''}
            disabled={loading}
            InputProps={{
              endAdornment: url && (
                <InputAdornment position="end">
                  <URLTypeIndicator type={urlType} />
                </InputAdornment>
              )
            }}
          />

          <ProcessingOptions
            options={uiOptions}
            onOptionChange={handleOptionChange}
            whisperModel={whisperModel}
            onWhisperModelChange={setWhisperModel}
            languageModel={languageModel}
            onLanguageModelChange={setLanguageModel}
            urlType={urlType}
          />

          <div className="space-y-4">
            {loading && (
              <div className="text-center">
                <CircularProgress variant="determinate" value={progress * 100} />
              </div>
            )}

            <Button
              type="submit"
              variant="contained"
              color="primary"
              fullWidth
              disabled={loading || !url}
            >
              {loading ? 'Processing...' : 'Submit URL'}
            </Button>
          </div>
        </form>
      </div>
    </main>
  );
} 