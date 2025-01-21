import { useSearchParams } from 'react-router-dom';

export function useQuizNavigation() {
  console.group('useQuizNavigation Hook');
  const [searchParams, setSearchParams] = useSearchParams();

  const currentQuestionIndex = parseInt(searchParams.get('question') || '0', 10);
  const selectedChapter = searchParams.get('chapter') || '';

  console.log('Current navigation state:', {
    currentQuestionIndex,
    selectedChapter,
    searchParams: Object.fromEntries(searchParams.entries())
  });

  const setCurrentQuestionIndex = (index: number) => {
    console.group('useQuizNavigation - setCurrentQuestionIndex');
    console.log('Setting question index to:', index);
    
    setSearchParams(prev => {
      const newParams = new URLSearchParams(prev);
      const chapter = newParams.get('chapter');
      
      // Only set question index if we have a chapter
      if (chapter) {
        newParams.set('question', index.toString());
        console.log('New search params:', Object.fromEntries(newParams.entries()));
      } else {
        console.warn('Attempted to set question index without chapter selected');
      }
      
      return newParams;
    });

    console.groupEnd();
  };

  const setSelectedChapter = (chapter: string) => {
    console.group('useQuizNavigation - setSelectedChapter');
    console.log('Setting selected chapter to:', chapter);
    
    setSearchParams(prev => {
      const newParams = new URLSearchParams(prev);
      if (chapter) {
        newParams.set('chapter', chapter);
        // Always reset question index when changing chapters
        newParams.set('question', '0');
        console.log('New search params with chapter:', Object.fromEntries(newParams.entries()));
      } else {
        // Clear both params when going back to chapter list
        newParams.delete('chapter');
        newParams.delete('question');
        console.log('Cleared search params');
      }
      return newParams;
    }, {
      replace: true // Use replace to avoid adding to browser history
    });

    console.groupEnd();
  };

  console.groupEnd();

  return {
    currentQuestionIndex,
    selectedChapter,
    setCurrentQuestionIndex,
    setSelectedChapter,
  };
} 