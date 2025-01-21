import { FileDownload, PictureAsPdf } from '@mui/icons-material';

interface DownloadsSectionProps {
  result?: {
    name?: string;
    [key: string]: any;
  };
  getDownloadLink: (path: string) => string;
}

const formatKey = (key: string): string => {
  const cleanKey = key.replace(/_path$/, '').replace(/_metadata$/, '');
  return cleanKey
    .split('_')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
};

const formatValue = (value: any): string => {
  if (value === null) return 'None';
  if (typeof value === 'object') {
    if (Array.isArray(value)) {
      return value.join(', ');
    }
    return JSON.stringify(value, null, 2);
  }
  return value.toString();
};

const DownloadsSection = ({ result, getDownloadLink }: DownloadsSectionProps) => {
  if (!result) {
    return (
      <div className="bg-blue-50 text-blue-700 p-4 rounded-md" role="alert">
        No downloads available
      </div>
    );
  }

  const handleCombinedDownload = () => {
    const downloadUrl = getDownloadLink(`/api/download/${result.name}/combined.pdf`);
    if (downloadUrl) {
      window.open(downloadUrl, '_blank');
    }
  };

  const downloadableFiles = Object.entries(result)
    .filter(([key]) => key.endsWith('_path'))
    .map(([key, value]) => ({
      key: formatKey(key),
      path: value as string
    }));

  const metadata = Object.entries(result)
    .filter(([key]) => !key.endsWith('_path'))
    .map(([key, value]) => ({
      key: formatKey(key),
      value: formatValue(value)
    }));

  return (
    <div>
      <button
        onClick={handleCombinedDownload}
        className="w-full mb-6 bg-red-600 hover:bg-red-700 text-white px-4 py-3 rounded-md font-medium flex items-center justify-center gap-2 transition-colors"
      >
        <PictureAsPdf className="w-6 h-6" />
        DOWNLOAD COMBINED PDF
      </button>

      <ul className="divide-y divide-gray-200">
        {downloadableFiles.map(({ key, path }) => (
          <li key={key} className="flex items-center py-3">
            <span className="mr-3 text-gray-500">
              {key.toLowerCase().includes('pdf') ? (
                <PictureAsPdf className="w-6 h-6" />
              ) : (
                <FileDownload className="w-6 h-6" />
              )}
            </span>
            <span className="flex-grow">{key}</span>
            <a
              href={getDownloadLink(path)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center px-3 py-1 border border-gray-300 text-sm rounded-md hover:bg-gray-50 transition-colors min-w-[120px] justify-center"
            >
              <FileDownload className="w-4 h-4 mr-1" />
              Download
            </a>
          </li>
        ))}
      </ul>

      {metadata.length > 0 && (
        <>
          <hr className="my-4 border-gray-200" />
          <ul className="divide-y divide-gray-200">
            {metadata.map(({ key, value }) => (
              <li key={key} className="py-3">
                <h3 className="font-medium text-gray-900">{key}</h3>
                <pre className="mt-1 text-sm text-gray-600 whitespace-pre-wrap">{value}</pre>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
};

export default DownloadsSection; 