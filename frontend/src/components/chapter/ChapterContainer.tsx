import { useState } from 'react'
import type { ChapterContainerProps } from '../../types/chapter'
import { ChapterAccordion } from './ChapterAccordion'

export default function ChapterContainer({ 
  chaptersContent, 
  screenshots = { screenshots: [] }, 
  getDownloadLink 
}: ChapterContainerProps) {
  const [expandedChapter, setExpandedChapter] = useState<number | null>(null)

  if (!chaptersContent || !Array.isArray(chaptersContent) || chaptersContent.length === 0) {
    return (
      <div className="p-4 bg-blue-50 text-blue-700 rounded-md">
        No chapter information available
      </div>
    )
  }

  return (
    <div>
      {chaptersContent.map((chapter, index) => {
        if (!chapter) return null

        return (
          <ChapterAccordion
            key={index}
            chapter={chapter}
            index={index}
            isExpanded={expandedChapter === index}
            onToggle={() => setExpandedChapter(expandedChapter === index ? null : index)}
            screenshots={screenshots.screenshots || []}
            getDownloadLink={getDownloadLink}
          />
        )
      })}
    </div>
  )
} 