import { useState, useEffect } from 'react'

const ACTIVE_TAB_KEY = 'praxis_active_tab'

export function useTabPersistence(defaultTab = 0) {
  const [activeTab, setActiveTab] = useState(() => {
    try {
      const savedTab = localStorage.getItem(ACTIVE_TAB_KEY)
      return savedTab ? parseInt(savedTab, 10) : defaultTab
    } catch {
      return defaultTab
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(ACTIVE_TAB_KEY, activeTab.toString())
    } catch (error) {
      console.warn('Failed to persist tab state:', error)
    }
  }, [activeTab])

  return {
    activeTab,
    setActiveTab
  }
} 