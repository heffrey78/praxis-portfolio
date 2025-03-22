import { useResultContext } from '../Result';
import { Typography } from '@mui/material';

export default function Downloads() {
  const { result, getDownloadLink } = useResultContext();

  if (!result?.result) {
    return (
      <Typography color="error" className="text-center p-8">
        No download links available
      </Typography>
    );
  }

  const downloadLinks = [
    { name: 'Overview', path: result.result.overview_path },
    { name: 'Summary', path: result.result.summary_path },
    { name: 'Transcript', path: result.result.transcript_path },
    { name: 'Chapters', path: result.result.chapters_path },
    { name: 'Quiz Questions', path: result.result.qa_pairs_path },
  ].filter((link): link is { name: string; path: string } => Boolean(link.path));

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Downloads</h2>
      <div className="grid gap-4">
        {downloadLinks.map(link => (
          <a
            key={link.name}
            href={getDownloadLink(link.path)}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 p-3 text-blue-600 hover:text-blue-800 bg-white rounded-lg border border-gray-200 hover:border-blue-300 transition-colors"
          >
            <span className="flex-1">{link.name}</span>
            <span className="text-sm text-gray-500">↓</span>
          </a>
        ))}
      </div>
    </div>
  );
} 