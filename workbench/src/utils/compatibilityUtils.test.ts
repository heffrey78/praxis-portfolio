import { describe, it, expect } from 'vitest';
import { canConnectTypes } from './compatibilityUtils';
import type { IOType } from '../types';

describe('canConnectTypes', () => {
  it('returns true for matching types', () => {
    // Given
    const output: IOType = { name: 'out', description: '', type: 'string', jsonSchema: null };
    const input: IOType = { name: 'in', description: '', type: 'string', jsonSchema: null };

    // When
    const result = canConnectTypes(output, input);

    // Then
    expect(result).toBe(true);
  });

  it('allows unknown input type', () => {
    // Given
    const output: IOType = { name: 'out', description: '', type: 'string', jsonSchema: null };
    const input: IOType = { name: 'in', description: '', type: 'unknown', jsonSchema: null };

    // When
    const result = canConnectTypes(output, input);

    // Then
    expect(result).toBe(true);
  });

  it('returns false for incompatible types', () => {
    // Given
    const output: IOType = { name: 'out', description: '', type: 'string', jsonSchema: null };
    const input: IOType = { name: 'in', description: '', type: 'number', jsonSchema: null };

    // When
    const result = canConnectTypes(output, input);

    // Then
    expect(result).toBe(false);
  });
});
