/**
 * Property tests for input validation
 * 
 * These tests use fast-check to validate properties of our input validation logic
 */

import * as fc from 'fast-check';
import { property } from '@fast-check/jest';

// Mock validation function (to be replaced with actual implementation)
function validateProjectIdea(idea: string): { isValid: boolean; errors: string[] } {
  const errors: string[] = [];
  
  if (!idea || idea.trim().length === 0) {
    errors.push('Project idea cannot be empty');
  }
  
  if (idea.length < 10) {
    errors.push('Project idea must be at least 10 characters');
  }
  
  if (idea.length > 1000) {
    errors.push('Project idea cannot exceed 1000 characters');
  }
  
  // Check for excessive whitespace
  if (idea.trim().length !== idea.length) {
    errors.push('Project idea should not have leading or trailing whitespace');
  }
  
  return {
    isValid: errors.length === 0,
    errors
  };
}

describe('Input Validation Property Tests', () => {
  // Property 1: Valid inputs should pass validation
  property(
    'Valid project ideas should pass validation',
    fc.string({ minLength: 10, maxLength: 1000 })
      .filter(s => s.trim().length >= 10 && s.trim().length <= 1000)
      .map(s => s.trim()),
    (validIdea) => {
      const result = validateProjectIdea(validIdea);
      expect(result.isValid).toBe(true);
      expect(result.errors).toHaveLength(0);
    }
  );

  // Property 2: Empty strings should fail validation
  property(
    'Empty strings should fail validation',
    fc.constant(''),
    (emptyString) => {
      const result = validateProjectIdea(emptyString);
      expect(result.isValid).toBe(false);
      expect(result.errors).toContain('Project idea cannot be empty');
    }
  );

  // Property 3: Strings that are too short should fail validation
  property(
    'Strings shorter than 10 characters should fail validation',
    fc.string({ minLength: 0, maxLength: 9 }),
    (shortString) => {
      const result = validateProjectIdea(shortString);
      expect(result.isValid).toBe(false);
      expect(result.errors).toContain('Project idea must be at least 10 characters');
    }
  );

  // Property 4: Strings that are too long should fail validation
  property(
    'Strings longer than 1000 characters should fail validation',
    fc.string({ minLength: 1001, maxLength: 2000 }),
    (longString) => {
      const result = validateProjectIdea(longString);
      expect(result.isValid).toBe(false);
      expect(result.errors).toContain('Project idea cannot exceed 1000 characters');
    }
  );

  // Property 5: Strings with leading/trailing whitespace should fail validation
  property(
    'Strings with leading or trailing whitespace should fail validation',
    fc.string({ minLength: 10, maxLength: 100 })
      .map(s => `  ${s}  `),
    (paddedString) => {
      const result = validateProjectIdea(paddedString);
      expect(result.isValid).toBe(false);
      expect(result.errors).toContain('Project idea should not have leading or trailing whitespace');
    }
  );

  // Property 6: Validation should be idempotent
  property(
    'Validation should be idempotent',
    fc.string({ minLength: 0, maxLength: 2000 }),
    (input) => {
      const result1 = validateProjectIdea(input);
      const result2 = validateProjectIdea(input);
      
      expect(result1.isValid).toBe(result2.isValid);
      expect(result1.errors).toEqual(result2.errors);
    }
  );

  // Property 7: Error messages should be informative
  property(
    'Error messages should describe the specific issue',
    fc.record({
      idea: fc.string({ minLength: 0, maxLength: 2000 }),
    }),
    ({ idea }) => {
      const result = validateProjectIdea(idea);
      
      if (!result.isValid) {
        result.errors.forEach(error => {
          expect(error).toBeTruthy();
          expect(typeof error).toBe('string');
          expect(error.length).toBeGreaterThan(0);
        });
      }
    }
  );
});