import React from 'react';
import { YouTube, Language, Error } from '@mui/icons-material';
import { Chip } from '@mui/material';
import { URLType } from '../types';

interface URLTypeIndicatorProps {
  type: URLType;
}

const URLTypeIndicator: React.FC<URLTypeIndicatorProps> = ({ type }) => {
  const config = {
    youtube: {
      icon: <YouTube fontSize="small" />,
      label: 'YouTube Video',
      color: 'error' as const
    },
    web: {
      icon: <Language fontSize="small" />,
      label: 'Web Content',
      color: 'primary' as const
    },
    invalid: {
      icon: <Error fontSize="small" />,
      label: 'Invalid URL',
      color: 'default' as const
    }
  };

  const { icon, label, color } = config[type];

  return (
    <Chip
      icon={icon}
      label={label}
      color={color}
      size="small"
      variant="outlined"
      className="ml-2"
    />
  );
};

export default URLTypeIndicator; 