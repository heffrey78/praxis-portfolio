import { NavLink, useParams } from 'react-router-dom';

interface NavItem {
  path: string;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { path: 'overview', label: 'Overview' },
  { path: 'transcript-summary', label: 'Summary' },
  { path: 'chapters', label: 'Chapters' },
  { path: 'transcript', label: 'Transcript' },
  { path: 'downloads', label: 'Downloads' },
  { path: 'quiz', label: 'Quiz' },
  { path: 'chat', label: 'Chat' }
];

export default function SubNavigation() {
  const { id } = useParams();

  return (
    <nav className="mt-6 border-b border-gray-200">
      <div className="flex space-x-8" role="tablist">
        {NAV_ITEMS.map(({ path, label }) => (
          <NavLink
            key={path}
            to={`/result/${id}/${path}`}
            role="tab"
            className={({ isActive }) => 
              `py-4 text-sm font-medium border-b-2 transition-colors ${
                isActive
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
} 