import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import MarkdownContent from './MarkdownContent'

describe('MarkdownContent', () => {
  it('renders markdown content with proper formatting', () => {
    const markdown = `
# Heading 1
## Heading 2
### Heading 3

This is a paragraph.

* List item 1
* List item 2
`

    render(<MarkdownContent content={markdown} />)

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Heading 1')
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Heading 2')
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Heading 3')
    expect(screen.getByText('This is a paragraph.')).toBeInTheDocument()
    expect(screen.getByRole('list')).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
  })
}) 