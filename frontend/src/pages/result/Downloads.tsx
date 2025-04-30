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
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8">
      <h2 className="text-2xl font-medium text-gray-900 dark:text-gray-100 mb-6">
        Downloads
      </h2>

      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 sm:p-6 md:p-8">
        <div className="grid gap-4">
          {downloadLinks.map((link) => (
            <a
              key={link.name}
              href={getDownloadLink(link.path)}
              download
              className="flex items-center gap-2 p-3 sm:p-4 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 bg-gray-50 dark:bg-gray-700 rounded-lg border border-gray-200 dark:border-gray-600 hover:border-blue-300 dark:hover:border-blue-600 transition-colors"
            >
              <span className="flex-shrink-0 w-6 h-6 flex items-center justify-center text-gray-400 dark:text-gray-500">
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  className="h-5 w-5"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                  />
                </svg>
              </span>
              <span className="flex-1 text-sm sm:text-base">{link.name}</span>
              <span className="flex-shrink-0 text-sm text-gray-500 dark:text-gray-400">
                Download
              </span>
            </a>
          ))}
        </div>
      </div>
    </div>
  );
} 