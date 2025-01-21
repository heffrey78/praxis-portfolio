import { Accordion, AccordionSummary, AccordionDetails } from '@mui/material'
import { ExpandMore as ExpandMoreIcon } from '@mui/icons-material'
import type { ChapterAccordionProps } from '../../types/chapter'
import { ChapterContent } from './ChapterContent'
import { ScreenshotGrid } from './ScreenshotGrid'
import { MarkdownContent } from './MarkdownContent'
import { timestampToSeconds, formatTime } from '../../utils/timeFormat'

const formatChapterTimestamp = (timestamp: string | number) => {
  // Convert to seconds if it's a string or number
  const seconds = typeof timestamp === 'number' ? timestamp : timestampToSeconds(timestamp);
  
  // Format the time using the existing formatTime utility and ensure HH:MM:SS format
  const formattedTime = formatTime(seconds);
  const [mins, secs] = formattedTime.split(':');
  
  // Ensure HH:MM:SS format with leading zeros
  const hours = Math.floor(Number(mins) / 60);
  const remainingMins = Number(mins) % 60;
  
  const timeStr = `${hours.toString().padStart(2, '0')}:${remainingMins.toString().padStart(2, '0')}:${secs.padStart(2, '0')}`;
  
  return `[${timeStr}]`;
};

export function ChapterAccordion({ 
  chapter, 
  index, 
  isExpanded, 
  onToggle,
  screenshots,
  getDownloadLink
}: ChapterAccordionProps) {
  const chapterStart = timestampToSeconds(chapter.start || 0)
  const chapterEnd = chapter.end ? timestampToSeconds(chapter.end) : undefined

  const formattedStart = formatChapterTimestamp(chapter.start || 0)
  const formattedEnd = chapter.end ? formatChapterTimestamp(chapter.end) : '[End]'

  const chapterScreenshots = screenshots.filter(screenshot => {
    if (!screenshot?.timestamp) return false
    const screenshotSeconds = timestampToSeconds(screenshot.timestamp)
    if (chapterEnd) {
      return screenshotSeconds >= chapterStart && screenshotSeconds <= chapterEnd
    }
    return screenshotSeconds >= chapterStart
  })

  return (
    <Accordion 
      expanded={isExpanded}
      onChange={onToggle}
      className="mb-1 shadow-none before:hidden border border-gray-100 rounded-lg hover:border-gray-200 transition-colors duration-200"
    >
      <AccordionSummary 
        expandIcon={<ExpandMoreIcon className="text-blue-600" />}
        className="min-h-0 p-4 hover:bg-gray-50/50 transition-colors duration-200"
      >
        <div className="flex flex-col w-full">
          <h2 className="text-2xl font-medium leading-normal text-gray-900 pb-2">
            {chapter.title || `Chapter ${index + 1}`}
          </h2>
          {chapter.summary && (
            <div>
              <div className="prose prose-sm max-w-none">
                <MarkdownContent>
                  {chapter.summary}
                </MarkdownContent>
              </div>
            </div>
          )}
          <div className="flex items-center">
            <span className="text-xs text-gray-400 font-mono">
              {formattedStart}-{formattedEnd}
            </span>
          </div>
        </div>
      </AccordionSummary>
      <AccordionDetails className="px-4 py-3 bg-gray-50/50">
        <div className="flex flex-col gap-6">

          {chapter.text && (
            <div>
              <div className="prose prose-sm max-w-none">
                <MarkdownContent>
                  {chapter.text}
                </MarkdownContent>
              </div>
            </div>
          )}

          {chapterScreenshots.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-2">Screenshots</h4>
              <ScreenshotGrid
                screenshots={chapterScreenshots}
                getDownloadLink={getDownloadLink}
              />
            </div>
          )}
        </div>
      </AccordionDetails>
    </Accordion>
  )
} 