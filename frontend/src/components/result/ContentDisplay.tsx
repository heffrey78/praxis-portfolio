import type { ContentDisplayProps } from '../../types/result'

export function ContentDisplay({ 
  content,
  resultData,
  getDownloadLink,
  navigate,
  activeTab
}: ContentDisplayProps) {
  const TabComponent = activeTab.component

  return (
    <TabComponent
      content={content}
      resultData={resultData}
      getDownloadLink={getDownloadLink}
      navigate={navigate}
    />
  )
} 