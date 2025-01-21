import React from 'react';
import {
  FormGroup,
  Tooltip,
  Switch,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Accordion,
  AccordionSummary,
  AccordionDetails
} from '@mui/material';
import {
  TextSnippet,
  Timer,
  Description,
  MenuBook,
  Image,
  Person,
  TextFields,
  ExpandMore as ExpandMoreIcon
} from '@mui/icons-material';

// Group options by category with help text
const youtubeOptions = {
  basic: {
    title: "Basic Features",
    options: [
      { 
        id: 'overview', 
        label: 'Structured Overview', 
        icon: Description,
        tooltip: 'Generate a structured overview with key points and questions'
      },
      { 
        id: 'transcriptSummary', 
        label: 'Transcript Summary', 
        icon: Description,
        tooltip: 'Create a concise summary of the video content'
      },
      { 
        id: 'chapters', 
        label: 'Chapters', 
        icon: Timer,
        tooltip: 'Automatically detect logical chapters in the video'
      },
      { 
        id: 'chapterSummary', 
        label: 'Chapter Summaries', 
        icon: MenuBook,
        tooltip: 'Generate summaries for each detected chapter'
      },
      {
        id: 'qaGeneration',
        label: 'Q&A Generation',
        icon: TextSnippet,
        tooltip: 'Generate questions and answers for each chapter'
      },
      { 
        id: 'overwrite', 
        label: 'Overwrite Existing', 
        icon: TextSnippet,
        tooltip: 'Delete existing results and reprocess everything from scratch'
      }
    ]
  },
  visual: {
    title: "Visual Analysis",
    options: [
      { 
        id: 'keyImageTimeStamps', 
        label: 'Key Image Timestamps', 
        icon: Image,
        tooltip: 'Detect and extract key frames from the video'
      },
      { 
        id: 'mainSpeakerDetection', 
        label: 'Main Speaker Detection', 
        icon: Person,
        tooltip: 'Identify and track main speakers in the video'
      },
      { 
        id: 'ocrText', 
        label: 'Extract Text from Images (OCR)', 
        icon: TextFields,
        tooltip: 'Extract text shown in slides or images'
      }
    ]
  }
};

interface ProcessingOptionsProps {
  options: {
    [key: string]: boolean;
  };
  onOptionChange: (optionId: string, value: boolean) => void;
  whisperModel: string;
  onWhisperModelChange: (model: string) => void;
  languageModel: string;
  onLanguageModelChange: (model: string) => void;
}

const ProcessingOptions: React.FC<ProcessingOptionsProps> = ({
  options,
  onOptionChange,
  whisperModel,
  onWhisperModelChange,
  languageModel,
  onLanguageModelChange
}) => {
  const [expanded, setExpanded] = React.useState<string | false>('basic');

  const handleAccordionChange = (panel: string) => (event: React.SyntheticEvent, isExpanded: boolean) => {
    setExpanded(isExpanded ? panel : false);
  };

  const renderOptionGroup = (groupKey: string, group: typeof youtubeOptions.basic) => (
    <Accordion
      key={groupKey}
      expanded={expanded === groupKey}
      onChange={handleAccordionChange(groupKey)}
      className="mb-1 bg-white shadow-sm"
    >
      <AccordionSummary
        expandIcon={<ExpandMoreIcon />}
        aria-controls={`${groupKey}-content`}
        id={`${groupKey}-header`}
        className="hover:bg-gray-50"
      >
        <h3 className="text-base font-medium">{group.title}</h3>
      </AccordionSummary>
      <AccordionDetails>
        <FormGroup>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {group.options.map(option => {
              const Icon = option.icon;
              return (
                <div key={option.id}>
                  <Tooltip title={option.tooltip} placement="top">
                    <div className="flex items-center">
                      <Icon className="mr-2 text-gray-500" />
                      <span className="flex-grow">{option.label}</span>
                      <Switch
                        checked={options[option.id] || false}
                        onChange={(e) => onOptionChange(option.id, e.target.checked)}
                        name={option.id}
                      />
                    </div>
                  </Tooltip>
                </div>
              );
            })}
          </div>
        </FormGroup>
      </AccordionDetails>
    </Accordion>
  );

  return (
    <>
      <div className="mb-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          <div>
            <FormControl fullWidth>
              <InputLabel id="whisper-model-label">Whisper Model</InputLabel>
              <Select
                labelId="whisper-model-label"
                value={whisperModel}
                label="Whisper Model"
                onChange={(e) => onWhisperModelChange(e.target.value)}
                className="bg-white"
              >
                <MenuItem value="tiny">Whisper Tiny</MenuItem>
                <MenuItem value="base">Whisper Base</MenuItem>
                <MenuItem value="small">Whisper Small</MenuItem>
                <MenuItem value="medium">Whisper Medium</MenuItem>
                <MenuItem value="large">Whisper Large</MenuItem>
              </Select>
              <p className="mt-2 text-sm text-gray-500">
                Used for transcription. Larger models are more accurate but slower.
              </p>
            </FormControl>
          </div>
          <div>
            <FormControl fullWidth>
              <InputLabel id="language-model-label">Language Model</InputLabel>
              <Select
                labelId="language-model-label"
                value={languageModel}
                label="Language Model"
                onChange={(e) => onLanguageModelChange(e.target.value)}
                className="bg-white"
              >
                <MenuItem value="gpt-4o">GPT-4o</MenuItem>
                <MenuItem value="gpt-4o-mini">GPT-4o Mini</MenuItem>
              </Select>
              <p className="mt-2 text-sm text-gray-500">
                Used for summaries and analysis. GPT-4o Mini is faster but less detailed.
              </p>
            </FormControl>
          </div>
        </div>
      </div>

      {Object.entries(youtubeOptions).map(([key, group]) => renderOptionGroup(key, group))}
    </>
  );
};

export default ProcessingOptions; 