export interface DownloadItem {
  path: string
  label: string
  description?: string
}

export interface DownloadItemProps {
  item: DownloadItem
  getDownloadLink: (path: string) => string
}

export interface DownloadsListProps {
  items: DownloadItem[]
  getDownloadLink: (path: string) => string
}

export interface DownloadsContainerProps {
  resultData?: {
    transcript_path?: string
    summary_path?: string
    chapters_path?: string
    metadata_path?: string
  }
  getDownloadLink: (path: string) => string
} 