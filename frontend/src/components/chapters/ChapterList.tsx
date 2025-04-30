import { useState } from 'react';
import { 
  Accordion, 
  AccordionSummary, 
  AccordionDetails, 
  Typography,
  List,
  ListItem,
  ListItemText,
  ThemeProvider,
  createTheme,
  useTheme as useMuiTheme
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import type { Chapter } from '../../types/chapters';
import { useTheme } from '../../context/ThemeContext';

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
  const { theme } = useTheme();
  const isDarkMode = theme === 'dark';

  // Create MUI theme based on app theme
  const muiTheme = createTheme({
    palette: {
      mode: isDarkMode ? 'dark' : 'light',
      primary: {
        main: '#3b82f6', // blue-500
      },
      background: {
        default: isDarkMode ? '#111827' : '#f9fafb',
        paper: isDarkMode ? '#1f2937' : '#ffffff',
      },
      text: {
        primary: isDarkMode ? '#f9fafb' : '#111827',
        secondary: isDarkMode ? '#d1d5db' : '#6b7280',
      },
    },
    components: {
      MuiAccordion: {
        styleOverrides: {
          root: {
            backgroundColor: isDarkMode ? '#1f2937' : '#ffffff',
            '&:before': {
              backgroundColor: isDarkMode ? '#374151' : 'rgba(0, 0, 0, 0.12)',
            },
          },
        },
      },
      MuiAccordionSummary: {
        styleOverrides: {
          root: {
            backgroundColor: isDarkMode ? '#1f2937' : '#ffffff',
          },
        },
      },
      MuiAccordionDetails: {
        styleOverrides: {
          root: {
            backgroundColor: isDarkMode ? '#1f2937' : '#ffffff',
          },
        },
      },
    },
  });

  const handleChange = (panel: string) => (event: React.SyntheticEvent, isExpanded: boolean) => {
    setExpanded(isExpanded ? panel : false);
  };

  return (
    <ThemeProvider theme={muiTheme}>
      <div className="space-y-4 w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
        {chapters.map((chapter, index) => (
          <Accordion
            key={index}
            expanded={expanded === `panel${index}`}
            onChange={handleChange(`panel${index}`)}
            className="dark:border dark:border-gray-700"
          >
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <div className="flex justify-between items-center w-full">
                <Typography variant="subtitle1" component="h3">
                  {chapter.title}
                </Typography>
                <Typography
                  variant="caption"
                  color="textSecondary"
                  className="ml-4"
                >
                  {formatTime(chapter.startTime)} -{" "}
                  {formatTime(chapter.endTime)}
                </Typography>
              </div>
            </AccordionSummary>
            <AccordionDetails>
              <div className="space-y-4">
                {chapter.summary && (
                  <div>
                    <Typography variant="subtitle2" gutterBottom>
                      Summary
                    </Typography>
                    <Typography>{chapter.summary}</Typography>
                  </div>
                )}

                {chapter.keyPoints && chapter.keyPoints.length > 0 && (
                  <div>
                    <Typography variant="subtitle2" gutterBottom>
                      Key Points
                    </Typography>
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
                    <Typography variant="subtitle2" gutterBottom>
                      Key Questions
                    </Typography>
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
    </ThemeProvider>
  );
} 