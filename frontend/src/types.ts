export type URLType = 'youtube' | 'web' | 'invalid';

export interface ProcessingOptions {
  urlType: URLType;
  transcriptSummary: boolean;
  chapters: boolean;
  chapterSummary: boolean;
  qaGeneration: boolean;
  overwrite: boolean;
  keyImageTimeStamps: boolean;
  mainSpeakerDetection: boolean;
  ocrText: boolean;
  overview: boolean;
  whisper_model: string;
  model: string;
}

export interface TaskResponse {
  task_id: string;
  status: string;
  progress: number;
  result?: {
    name: string;
    transcript_path?: string;
    summary_path?: string;
    chapters_path?: string;
    chapter_summaries_path?: string;
    qa_pairs_path?: string;
    overview_path?: string;
    screenshots_metadata?: string;
  };
  error?: string;
} 