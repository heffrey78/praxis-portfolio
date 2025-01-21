export interface Chapter {
  title: string;
  summary: string;
}

export interface MultipleChoiceOption {
  answer: string;
  isCorrect: boolean;
  explanation: string;
}

export interface MultipleChoiceQuestion {
  type: 'MULTIPLE_CHOICE';
  question: string;
  options: MultipleChoiceOption[];
  chapter_title: string;
  chapter_start: number;
}

export interface FreeResponseQuestion {
  type: 'FREE_RESPONSE';
  question: string;
  expectedAnswer: string;
  chapter_title: string;
  chapter_start: number;
}

export type QAPair = MultipleChoiceQuestion | FreeResponseQuestion;

export interface ProcessedContentData {
  overview?: {
    overview: string;
    key_points: string[];
    key_questions: string[];
  };
  summary?: string;
  transcript?: string;
  chapters?: Chapter[];
  folder_path?: string;
  qa_pairs?: QAPair[];
}

export interface ResultData {
  video_title?: string;
  name?: string;
  folder_path?: string;
  overview_path?: string;
  chapters_path?: string;
  chapters?: Chapter[];
  transcript_path?: string;
  summary_path?: string;
  chapter_summaries_path?: string;
  metadata_path?: string;
  screenshots_metadata?: string;
  qa_pairs_path?: string;
}

export interface ProcessedContent {
  result?: ProcessedContentData;
}

export interface Result {
  result?: ResultData;
}

export interface TabConfig {
  id: string;
  label: string;
  component: React.ComponentType<any>;
  href?: string;
}

export interface ResultHeaderProps {
  title: string
  onBack: () => void
}

export interface TabNavigationProps {
  tabs: TabConfig[]
  activeTab: number
  onChange: (newValue: number) => void
}

export interface ContentDisplayProps {
  content?: ProcessedContentData
  resultData?: ResultData
  getDownloadLink: (path: string) => string
  navigate: (timestamp: string) => void
  activeTab: TabConfig
}

export interface ResultContainerProps {
  onBack: () => void
  result: Result
  processedContent: ProcessedContent
  getDownloadLink: (path: string) => string
  isLoading?: boolean
} 