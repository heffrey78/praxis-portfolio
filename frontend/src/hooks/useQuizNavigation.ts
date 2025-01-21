import { useSearchParams } from 'react-router-dom';

export function useQuizNavigation() {
  const [searchParams, setSearchParams] = useSearchParams();

  const currentQuestionIndex = parseInt(searchParams.get('question') || '0', 10);
  const selectedChapter = searchParams.get('chapter') || '';

  const setCurrentQuestionIndex = (index: number) => {
    setSearchParams(prev => {
      const newParams = new URLSearchParams(prev);
      newParams.set('question', index.toString());
      return newParams;
    });
  };

  const setSelectedChapter = (chapter: string) => {
    setSearchParams(prev => {
      const newParams = new URLSearchParams(prev);
      if (chapter) {
        newParams.set('chapter', chapter);
        // Reset question index when changing chapters
        newParams.set('question', '0');
      } else {
        // Clear both params when going back to chapter list
        newParams.delete('chapter');
        newParams.delete('question');
      }
      return newParams;
    });
  };

  return {
    currentQuestionIndex,
    selectedChapter,
    setCurrentQuestionIndex,
    setSelectedChapter,
  };
} 