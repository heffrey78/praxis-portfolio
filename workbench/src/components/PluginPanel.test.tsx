import { describe, it, expect } from 'vitest';
import { PluginPanel } from './PluginPanel';
import { NodeType } from '../types';
import { render, screen } from '../test/test-utils';

const plugins = [
  {
    type: NodeType.Source,
    name: 'Load Image',
    description: 'load image',
    inputTypes: [],
    outputTypes: [],
    configFields: [],
    category: 'Sources',
  },
  {
    type: NodeType.Transform,
    name: 'Resize Image',
    description: 'resize image',
    inputTypes: [],
    outputTypes: [],
    configFields: [],
    category: 'Transforms',
  },
];

describe('PluginPanel', () => {
  it('filters plugins by search term', async () => {
    // Given
    const { user } = render(
      <PluginPanel plugins={plugins} isSmartBuilderActive={false} selectedNode={null} />,
    );

    // When
    await user.type(screen.getByRole('textbox'), 'Resize');

    // Then
    expect(screen.queryByText('Load Image')).not.toBeInTheDocument();
    expect(screen.getByText('Resize Image')).toBeInTheDocument();
  });
});
