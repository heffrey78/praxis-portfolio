import { Overview } from '../../types/overview';
import { OverviewSection } from './OverviewSection';
import { ListSection } from './ListSection';

interface OverviewContainerProps {
  overview: Overview | null;
}

export function OverviewContainer({ overview }: OverviewContainerProps) {
  if (!overview) {
    return null;
  }

  return (
    <div className="w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem] mx-auto px-4 sm:px-6 md:px-8 lg:px-10 py-8 space-y-8 dark:text-gray-100">
      {/* Overview Section */}
      <OverviewSection title="Overview" content={overview.overview} />

      {/* Key Points Section */}
      {overview.key_points && overview.key_points.length > 0 && (
        <ListSection
          title="Key Points"
          items={overview.key_points}
          icon={
            <svg
              className="w-6 h-6"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
          }
        />
      )}

      {/* Key Questions Section */}
      {overview.key_questions && overview.key_questions.length > 0 && (
        <ListSection
          title="Key Questions"
          items={overview.key_questions}
          icon={
            <svg
              className="w-6 h-6"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M9.879 7.519c1.171-1.025 3.071-1.025 4.242 0 1.172 1.025 1.172 2.687 0 3.712-.203.179-.43.326-.67.442-.745.361-1.45.999-1.45 1.827v.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
              />
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 17h.01"
              />
            </svg>
          }
        />
      )}
    </div>
  );
} 