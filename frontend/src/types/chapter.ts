export interface Screenshot {
  path?: string
  timestamp?: string
}

export interface Screenshots {
  screenshots?: Screenshot[]
}

export interface Chapter {
  title?: string
  start?: string | number
  end?: string | number
  summary?: string
  text?: string
}

export interface ChapterAccordionProps {
  chapter: Chapter
  index: number
  isExpanded: boolean
  onToggle: () => void
  screenshots: Screenshot[]
  getDownloadLink: (path: string) => string
}

export interface ChapterContentProps {
  text: string
  isExpanded: boolean
  onToggle: () => void
}

export interface ScreenshotGridProps {
  screenshots: Screenshot[]
  getDownloadLink: (path: string) => string
}

export interface TimeDisplayProps {
  start: string | number
  end?: string | number
}

export interface ChapterContainerProps {
  chaptersContent: Chapter[] | null
  screenshots?: Screenshots
  getDownloadLink: (path: string) => string
}

export interface MarkdownContentProps {
  children: string
} 