# Workbench Linting Setup

This project uses ESLint, Prettier, TypeScript, and Vitest to maintain code quality and consistency.

## Available Commands

- `npm run lint` - Run ESLint to check for code issues
- `npm run lint:fix` - Run ESLint and automatically fix issues where possible
- `npm run format` - Format code using Prettier
- `npm run format:check` - Check if files are properly formatted
- `npm run test` - Run tests in watch mode
- `npm run test:run` - Run tests once without watching
- `npm run typecheck` - Run TypeScript type checking

## Pre-commit Hooks

The project uses Husky and lint-staged to automatically:

1. Run ESLint to fix any fixable issues
2. Format code with Prettier

This happens whenever you commit code to ensure code quality.

## Configuration Files

- `eslint.config.js` - ESLint configuration (ESLint v9 flat config format)
- `.prettierrc` - Prettier configuration
- `.prettierignore` - Files to be ignored by Prettier
- `.lintstagedrc.json` - lint-staged configuration
- `.husky/pre-commit` - Husky pre-commit hook 