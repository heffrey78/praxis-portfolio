import { useState } from 'react';
import { TextField, Button, CircularProgress, InputAdornment } from '@mui/material';
import ProcessingOptions from '../components/ProcessingOptions';
import URLTypeIndicator from '../components/URLTypeIndicator';
import { useNavigate } from 'react-router-dom';
import type { URLType } from '../types';
import { detectURLType } from '../utils/urlUtils';
import { usePipelineRunMutation } from '../generated/graphql';

interface UIOptions {
  [key: string]: boolean;
}

export default function Home() {
  const [url, setUrl] = useState('');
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
  const [runPipeline, { loading }] = usePipelineRunMutation({
    onCompleted: (data) => {
      console.log('✅ [RunPipeline] Mutation completed:', {
        taskId: data.pipelineRun.taskId,
        status: data.pipelineRun.status
      });
    },
    onError: (error) => {
      console.error('❌ [RunPipeline] Mutation error:', error);
    }
  });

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

    console.log('🔄 [RunPipeline] Starting pipeline for URL:', url);
    setError(null);
    setProgress(0);

    try {
      const urlType = detectURLType(url);
      if (urlType === 'invalid') {
        throw new Error('Invalid URL provided');
      }

      console.log('📝 [RunPipeline] Preparing mutation variables:', {
        url,
        basePipeline: "youtube_full_analysis",
        options: {
          structuredOverview: uiOptions.overview,
          sections: uiOptions.chapters,
          qaGeneration: uiOptions.qaGeneration,
          contentSummary: uiOptions.transcriptSummary,
          sectionSummaries: uiOptions.chapterSummary,
          overwriteExisting: uiOptions.overwrite,
          whisperModel,
          languageModel
        }
      });

      const result = await runPipeline({
        variables: {
          input: {
            pipeline: "youtube_full_analysis",
            url,
            structuredOverview: uiOptions.overview,
            sections: uiOptions.chapters,
            qaGeneration: uiOptions.qaGeneration,
            contentSummary: uiOptions.transcriptSummary,
            sectionSummaries: uiOptions.chapterSummary,
            overwriteExisting: uiOptions.overwrite,
            whisperModel,
            languageModel
          }
        }
      });

      if (!result.data) {
        throw new Error('No data returned from pipeline');
      }

      const { taskId } = result.data.pipelineRun;
      console.log('✅ [RunPipeline] Pipeline started successfully:', {
        taskId,
        url
      });
      
      // Navigate directly to the result page
      navigate(`/result/${taskId}`);
    } catch (err) {
      console.error('❌ [RunPipeline] Error starting pipeline:', err);
      setError(err instanceof Error ? err.message : 'Failed to process video');
    }
  };

  return (
    <main className="container w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-md dark:shadow-gray-900/30 p-4 sm:p-6 md:p-8">
        <form onSubmit={handleSubmit} className="space-y-6">
          <TextField
            fullWidth
            label="Enter YouTube URL"
            placeholder="https://youtube.com/watch?v=..."
            value={url}
            onChange={handleUrlChange}
            error={!!error}
            helperText={error || ""}
            disabled={loading}
            InputProps={{
              endAdornment: url && (
                <InputAdornment position="end">
                  <URLTypeIndicator type={urlType} />
                </InputAdornment>
              ),
              className: "dark:text-gray-200",
            }}
            InputLabelProps={{
              className: "dark:text-gray-300",
            }}
            className="dark:bg-gray-800"
            sx={{
              "& .MuiOutlinedInput-root": {
                "& fieldset": {
                  borderColor: "rgba(156, 163, 175, 0.5)",
                },
                "&:hover fieldset": {
                  borderColor: "rgba(156, 163, 175, 0.8)",
                },
                "&.Mui-focused fieldset": {
                  borderColor: "#3b82f6",
                },
              },
              "& .MuiFormHelperText-root": {
                color: (theme) =>
                  theme.palette.mode === "dark"
                    ? "rgba(239, 68, 68, 0.8)"
                    : undefined,
              },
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
                <CircularProgress
                  variant="determinate"
                  value={progress * 100}
                />
              </div>
            )}

            <Button
              type="submit"
              variant="contained"
              color="primary"
              fullWidth
              disabled={loading || !url}
              className="bg-blue-600 dark:bg-blue-700 hover:bg-blue-700 dark:hover:bg-blue-800"
            >
              {loading ? "Processing..." : "Submit URL"}
            </Button>
          </div>
        </form>
      </div>
    </main>
  );
} 