interface ListItemProps {
  text: string;
}

export function ListItem({ text }: ListItemProps) {
  return (
    <li className="flex items-center py-2 px-2 rounded transition-colors duration-200 hover:bg-gray-50 dark:hover:bg-gray-700">
      <span className="flex-shrink-0 w-7 flex items-center justify-center">
        <svg
          className="w-1.5 h-1.5 text-gray-400 dark:text-gray-500"
          viewBox="0 0 6 6"
          fill="currentColor"
        >
          <circle cx="3" cy="3" r="3" />
        </svg>
      </span>
      <span className="text-sm sm:text-base md:text-lg text-gray-900 dark:text-gray-200 leading-relaxed">
        {text}
      </span>
    </li>
  );
} 