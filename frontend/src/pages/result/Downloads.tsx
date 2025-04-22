import { useOutletContext } from 'react-router-dom';
import { Typography, CircularProgress } from '@mui/material';
import type { ResultOutletContext } from '../Result';

export default function Downloads() {
  const { taskId, getArtifactUrl, pipelineStatus } = useOutletContext<ResultOutletContext>();
  
  // Determine if the pipeline is complete
  const isComplete = pipelineStatus?.isComplete || false;
  
  if (!isComplete || !taskId) {
    return (
      <div className="flex justify-center p-8">
        <CircularProgress size={24} className="mr-3" />
        <Typography className="text-gray-500 dark:text-gray-400">
          {!isComplete ? "Processing... Downloads will be available when complete." : "No download links available"}
        </Typography>
      </div>
    );
  }

  // Function to generate download links
  const getDownloadLink = (path: string) => {
    return getArtifactUrl(path);
  };

  const downloadLinks = [
    { name: 'Overview (JSON)', path: 'json/overview.json' },
    { name: 'Overview (Text)', path: 'text/overview.txt' },
    { name: 'Summary (JSON)', path: 'json/summary.json' },
    { name: 'Transcript', path: 'text/timestamped_transcript.txt' },
    { name: 'Chapters', path: 'json/chapters.json' },
  ];

  return (
    <div className="max-w-4xl mx-auto px-8 py-8">
      <h2 className="text-2xl font-medium text-gray-900 dark:text-gray-100 mb-6">Downloads</h2>
      <div className="grid gap-4">
        {downloadLinks.map(link => (
          <a
            key={link.name}
            href={getDownloadLink(link.path)}
            download
            className="flex items-center gap-2 p-4 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 hover:border-blue-300 dark:hover:border-blue-600 transition-colors"
          >
            <span className="flex-1">{link.name}</span>
            <span className="text-sm text-gray-500 dark:text-gray-400">↓</span>
          </a>
        ))}
      </div>
    </div>
  );
} 