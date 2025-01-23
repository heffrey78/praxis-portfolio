import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import URLTypeIndicator from './URLTypeIndicator';

describe('URLTypeIndicator', () => {
  it('should show YouTube indicator for YouTube URLs', () => {
    render(<URLTypeIndicator type="youtube" />);
    
    const chip = screen.getByText('YouTube Video');
    expect(chip).toBeInTheDocument();
    expect(chip.closest('.MuiChip-root')).toHaveClass('MuiChip-colorError');
  });

  it('should show web content indicator for web URLs', () => {
    render(<URLTypeIndicator type="web" />);
    
    const chip = screen.getByText('Web Content');
    expect(chip).toBeInTheDocument();
    expect(chip.closest('.MuiChip-root')).toHaveClass('MuiChip-colorPrimary');
  });

  it('should show invalid indicator for invalid URLs', () => {
    render(<URLTypeIndicator type="invalid" />);
    
    const chip = screen.getByText('Invalid URL');
    expect(chip).toBeInTheDocument();
    expect(chip.closest('.MuiChip-root')).toHaveClass('MuiChip-colorDefault');
  });
}); 