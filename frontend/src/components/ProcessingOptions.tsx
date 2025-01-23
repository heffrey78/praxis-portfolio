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
  AccordionDetails,
  FormControlLabel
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
import { URLType } from '../types';

// Group options by category with help text
const contentOptions = {
  basic: {
    title: "Basic Features",
    options: [
      { 
        id: 'overview', 
        label: 'Structured Overview', 
        icon: Description,
        tooltip: 'Generate a structured overview with key points and questions',
        supportedTypes: ['youtube', 'web']
      },
      { 
        id: 'transcriptSummary', 
        label: 'Content Summary', 
        icon: Description,
        tooltip: 'Create a concise summary of the content',
        supportedTypes: ['youtube', 'web']
      },
      { 
        id: 'chapters', 
        label: 'Sections', 
        icon: Timer,
        tooltip: 'Automatically detect logical sections in the content',
        supportedTypes: ['youtube', 'web']
      },
      { 
        id: 'chapterSummary', 
        label: 'Section Summaries', 
        icon: MenuBook,
        tooltip: 'Generate summaries for each detected section',
        supportedTypes: ['youtube', 'web']
      },
      {
        id: 'qaGeneration',
        label: 'Q&A Generation',
        icon: TextSnippet,
        tooltip: 'Generate questions and answers for each section',
        supportedTypes: ['youtube', 'web']
      },
      { 
        id: 'overwrite', 
        label: 'Overwrite Existing', 
        icon: TextSnippet,
        tooltip: 'Delete existing results and reprocess everything from scratch',
        supportedTypes: ['youtube', 'web']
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
        tooltip: 'Detect and extract key frames from the video',
        supportedTypes: ['youtube']
      },
      { 
        id: 'mainSpeakerDetection', 
        label: 'Main Speaker Detection', 
        icon: Person,
        tooltip: 'Identify and track main speakers in the video',
        supportedTypes: ['youtube']
      },
      { 
        id: 'ocrText', 
        label: 'Extract Text from Images (OCR)', 
        icon: TextFields,
        tooltip: 'Extract text shown in slides or images',
        supportedTypes: ['youtube']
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
  urlType?: URLType;
}

const ProcessingOptions: React.FC<ProcessingOptionsProps> = ({
  options,
  onOptionChange,
  whisperModel,
  onWhisperModelChange,
  languageModel,
  onLanguageModelChange,
  urlType = 'youtube'
}) => {
  const [expanded, setExpanded] = React.useState<string | false>('basic');

  const handleAccordionChange = (panel: string) => (event: React.SyntheticEvent, isExpanded: boolean) => {
    setExpanded(isExpanded ? panel : false);
  };

  const handleChange = (optionId: string) => (_: React.ChangeEvent<HTMLInputElement>) => {
    onOptionChange(optionId, !options[optionId]);
  };

  const renderOptionGroup = (groupKey: string, group: typeof contentOptions.basic) => (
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
                        onChange={handleChange(option.id)}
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
    <div className="space-y-4">
      <Accordion defaultExpanded>
        <AccordionSummary
          id="basic-header"
          aria-controls="basic-content"
          className="hover:bg-gray-50"
        >
          <h3 className="text-base font-medium">Processing Options</h3>
        </AccordionSummary>
        <AccordionDetails>
          <FormGroup>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {contentOptions.basic.options
                .filter(option => option.supportedTypes.includes(urlType))
                .map(option => (
                  <FormControlLabel
                    key={option.id}
                    className="m-0"
                    control={
                      <Switch
                        checked={options[option.id] || false}
                        onChange={handleChange(option.id)}
                        name={option.id}
                      />
                    }
                    label={
                      <Tooltip title={option.tooltip}>
                        <div className="flex items-center text-sm">
                          <option.icon className="mr-2 text-gray-500" />
                          <span>{option.label}</span>
                        </div>
                      </Tooltip>
                    }
                  />
                ))}
            </div>
          </FormGroup>
        </AccordionDetails>
      </Accordion>

      {urlType === 'youtube' && (
        <Accordion>
          <AccordionSummary
            id="visual-header"
            aria-controls="visual-content"
            className="hover:bg-gray-50"
          >
            <h3 className="text-base font-medium">Visual Analysis</h3>
          </AccordionSummary>
          <AccordionDetails>
            <FormGroup>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {contentOptions.visual.options.map(option => (
                  <FormControlLabel
                    key={option.id}
                    className="m-0"
                    control={
                      <Switch
                        checked={options[option.id] || false}
                        onChange={handleChange(option.id)}
                        name={option.id}
                      />
                    }
                    label={
                      <Tooltip title={option.tooltip}>
                        <div className="flex items-center text-sm">
                          <option.icon className="mr-2 text-gray-500" />
                          <span>{option.label}</span>
                        </div>
                      </Tooltip>
                    }
                  />
                ))}
              </div>
            </FormGroup>
          </AccordionDetails>
        </Accordion>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
        {urlType === 'youtube' && (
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
        )}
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
              <MenuItem value="gpt-4o">GPT-4 Optimized</MenuItem>
              <MenuItem value="gpt-4">GPT-4</MenuItem>
              <MenuItem value="gpt-3.5">GPT-3.5</MenuItem>
            </Select>
            <p className="mt-2 text-sm text-gray-500">
              Used for summaries and Q&A. GPT-4 is more capable but slower.
            </p>
          </FormControl>
        </div>
      </div>
    </div>
  );
};

export default ProcessingOptions; 