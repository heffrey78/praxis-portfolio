import { useState, useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

const ACTIVE_TAB_KEY = 'praxis_active_tab'

// Define tab paths for SEO-friendly URLs
const DEFAULT_TABS = ['overview', 'summary', 'chapters', 'transcript']

export function useTabPersistence(defaultTab = 0, tabPaths = DEFAULT_TABS) {
  const location = useLocation()
  const navigate = useNavigate()
  
  // Initialize from URL path first, then fallback to localStorage, then default
  const [activeTab, setActiveTab] = useState(() => {
    // Get the current path without leading slash
    const currentPath = location.pathname
    const pathSegments = currentPath.split('/')
    const lastSegment = pathSegments[pathSegments.length - 1]
    
    // If last segment matches a tab path, use that index
    const pathIndex = tabPaths.findIndex(path => path === lastSegment)
    if (pathIndex >= 0) {
      return pathIndex
    }
    
    // If we're on a base path (no tab segment), check localStorage
    try {
      const savedTab = localStorage.getItem(ACTIVE_TAB_KEY)
      return savedTab ? parseInt(savedTab, 10) : defaultTab
    } catch {
      return defaultTab
    }
  })

  // Update URL when tab changes
  useEffect(() => {
    if (activeTab !== null && tabPaths[activeTab]) {
      // Get the base path without the tab segment
      const pathSegments = location.pathname.split('/')
      
      // If the last segment is a known tab, remove it
      if (tabPaths.includes(pathSegments[pathSegments.length - 1])) {
        pathSegments.pop()
      }
      
      // Add the new tab path
      const newPath = [...pathSegments, tabPaths[activeTab]].join('/')
      
      // Only navigate if the path is different
      if (newPath !== location.pathname) {
        navigate(newPath, { replace: true })
      }
    }
  }, [activeTab, location.pathname, navigate, tabPaths])

  // Also keep localStorage in sync for backward compatibility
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