import { useState } from 'react';
import { 
  Accordion, 
  AccordionSummary, 
  AccordionDetails, 
  Typography,
  List,
  ListItem,
  ListItemText
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import type { Chapter } from '../../types/chapters';

interface ChapterListProps {
  chapters: Chapter[];
}

function formatTime(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${remainingSeconds.toString().padStart(2, '0')}`;
  } else {
    return `${minutes.toString().padStart(2, '0')}:${remainingSeconds.toString().padStart(2, '0')}`;
  }
}

export function ChapterList({ chapters }: ChapterListProps) {
  const [expanded, setExpanded] = useState<string | false>(false);

  const handleChange = (panel: string) => (event: React.SyntheticEvent, isExpanded: boolean) => {
    setExpanded(isExpanded ? panel : false);
  };

  return (
    <div className="space-y-4">
      {chapters.map((chapter, index) => (
        <Accordion
          key={index}
          expanded={expanded === `panel${index}`}
          onChange={handleChange(`panel${index}`)}
        >
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>
            <div className="flex justify-between items-center w-full">
              <Typography variant="subtitle1" component="h3">
                {chapter.title}
              </Typography>
              <Typography variant="caption" color="textSecondary" className="ml-4">
                {formatTime(chapter.startTime)} - {formatTime(chapter.endTime)}
              </Typography>
            </div>
          </AccordionSummary>
          <AccordionDetails>
            <div className="space-y-4">
              {chapter.summary && (
                <div>
                  <Typography variant="subtitle2" gutterBottom>Summary</Typography>
                  <Typography>{chapter.summary}</Typography>
                </div>
              )}
              
              {chapter.keyPoints && chapter.keyPoints.length > 0 && (
                <div>
                  <Typography variant="subtitle2" gutterBottom>Key Points</Typography>
                  <List dense>
                    {chapter.keyPoints.map((point, i) => (
                      <ListItem key={i}>
                        <ListItemText primary={point} />
                      </ListItem>
                    ))}
                  </List>
                </div>
              )}

              {chapter.keyQuestions && chapter.keyQuestions.length > 0 && (
                <div>
                  <Typography variant="subtitle2" gutterBottom>Key Questions</Typography>
                  <List dense>
                    {chapter.keyQuestions.map((question, i) => (
                      <ListItem key={i}>
                        <ListItemText primary={question} />
                      </ListItem>
                    ))}
                  </List>
                </div>
              )}
            </div>
          </AccordionDetails>
        </Accordion>
      ))}
    </div>
  );
} 