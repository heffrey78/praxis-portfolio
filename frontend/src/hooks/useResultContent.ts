import { RESULT_TABS } from '../components/result/tabs'
import type { TabConfig, Result, ProcessedContent } from '../types/result'
import { useTabPersistence } from './useTabPersistence'

interface UseResultContentProps {
  result: Result
  processedContent: ProcessedContent
}

interface UseResultContentReturn {
  title: string
  activeTab: number
  activeTabConfig: TabConfig
  tabs: TabConfig[]
  handleTabChange: (newValue: number) => void
  switchToTab: (tabId: string) => void
}

export function useResultContent({ result, processedContent }: UseResultContentProps): UseResultContentReturn {
  const { activeTab, setActiveTab } = useTabPersistence(0)
  const resultData = result.result
  const tabs = Object.values(RESULT_TABS) as TabConfig[]

  // Extract video ID from the transcript path and set folder_path
  if (resultData?.transcript_path) {
    const videoId = resultData.transcript_path.split('/').at(-2)
    if (videoId && resultData) {
      resultData.folder_path = `/api/download/${videoId}`
    }
  }

  const title = resultData?.video_title || resultData?.name || 'Results'
  const activeTabConfig = tabs[activeTab] || tabs[0]

  const handleTabChange = (newValue: number) => {
    setActiveTab(newValue)
  }

  const switchToTab = (tabId: string) => {
    const tabIndex = tabs.findIndex(tab => tab.id === tabId)
    if (tabIndex !== -1) {
      setActiveTab(tabIndex)
    }
  }

  return {
    title,
    activeTab,
    activeTabConfig,
    tabs,
    handleTabChange,
    switchToTab
  }
} 