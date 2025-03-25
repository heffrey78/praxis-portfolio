import { useState, useEffect, useRef, useCallback } from 'react';

interface UseArtifactResult<T> {
  data: T | null;
  isLoading: boolean;
  error: string | null;
  setData: (data: T | null) => void;
}

/**
 * Hook to load an artifact from the API
 * @param url - The URL to fetch the artifact from
 * @param defaultValue - Optional default value to use if the fetch fails
 * @param formatData - Optional function to format the data after fetching
 * @returns The artifact data and loading state
 */
export function useArtifact<T>(
  url: string, 
  defaultValue: T | null = null,
  formatData?: (data: any) => T
): UseArtifactResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Use refs to prevent dependency issues
  const urlRef = useRef(url);
  const defaultValueRef = useRef(defaultValue);
  const formatDataRef = useRef(formatData);
  const isFetchingRef = useRef(false);
  
  // Update refs when props change
  useEffect(() => {
    urlRef.current = url;
    defaultValueRef.current = defaultValue;
    formatDataRef.current = formatData;
  }, [url, defaultValue, formatData]);

  // Memoize fetchData to avoid recreation on renders
  const fetchData = useCallback(async () => {
    // Skip if already fetching
    if (isFetchingRef.current) return;
    
    const currentUrl = urlRef.current;
    if (!currentUrl) {
      setIsLoading(false);
      setError('No URL provided');
      return;
    }
    
    try {
      // Mark as fetching
      isFetchingRef.current = true;
      console.log(`🔄 [Artifact] Fetching from ${currentUrl}`);
      setIsLoading(true);
      setError(null);

      const response = await fetch(currentUrl);
      
      if (!response.ok) {
        // Special handling for 404s
        if (response.status === 404) {
          console.warn(`⚠️ [Artifact] Resource not found (404): ${currentUrl}`);
          // If we have a default value, use it instead of throwing
          if (defaultValueRef.current !== null) {
            console.log(`ℹ️ [Artifact] Using default value for ${currentUrl}`);
            setData(defaultValueRef.current);
            setIsLoading(false);
            isFetchingRef.current = false;
            return;
          }
        }
        
        throw new Error(`Failed to fetch: ${response.statusText} (${response.status})`);
      }

      const contentType = response.headers.get('content-type');
      let result: any;

      if (contentType?.includes('application/json')) {
        result = await response.json();
        console.log(`✅ [Artifact] JSON data loaded from ${currentUrl.split('/').pop()}`);
      } else {
        result = await response.text();
        console.log(`✅ [Artifact] Text data loaded from ${currentUrl.split('/').pop()} (${result.length} chars)`);
      }

      // Apply formatting if provided
      if (formatDataRef.current) {
        result = formatDataRef.current(result);
      }

      setData(result as T);
    } catch (err) {
      console.error(`❌ [Artifact] Error fetching ${currentUrl}:`, err);
      setError(err instanceof Error ? err.message : 'Failed to fetch data');
      
      // Use default value if provided
      if (defaultValueRef.current !== null) {
        console.log(`ℹ️ [Artifact] Using default value after error for ${currentUrl}`);
        setData(defaultValueRef.current);
      }
    } finally {
      setIsLoading(false);
      // Clear fetching flag
      isFetchingRef.current = false;
    }
  }, []);

  // Initialize fetch on mount with stable dependencies
  useEffect(() => {
    // Reset state when URL changes
    if (!url) {
      setIsLoading(false);
      return;
    }
    
    setIsLoading(true);
    setError(null);
    
    // Execute fetch
    fetchData();
    
    // Only re-fetch when the URL changes, not every time formatData or defaultValue changes
  }, [url, fetchData]);

  return { data, isLoading, error, setData };
} 