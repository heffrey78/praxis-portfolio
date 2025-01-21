# React + TypeScript + Vite

![E2E Tests](https://github.com/avcompressiontoolkit/avct/actions/workflows/playwright.yml/badge.svg)
![Unit Tests](https://github.com/avcompressiontoolkit/avct/actions/workflows/unit-tests.yml/badge.svg)

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

## Testing

The project uses two types of tests:

1. **Unit Tests**: Using Vitest and React Testing Library
   ```bash
   npm run test        # Run tests in watch mode
   npm run test run    # Run tests once
   ```

2. **E2E Tests**: Using Playwright
   ```bash
   npm run test:e2e   # Run E2E tests
   ```

Test reports are automatically generated and uploaded as artifacts in GitHub Actions.

## Development

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react/README.md) uses [Babel](https://babeljs.io/) for Fast Refresh
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react-swc) uses [SWC](https://swc.rs/) for Fast Refresh

## Expanding the ESLint configuration

If you are developing a production application, we recommend updating the configuration to enable type aware lint rules:

- Configure the top-level `parserOptions` property like this:

```js
export default tseslint.config({
  languageOptions: {
    // other options...
    parserOptions: {
      project: ['./tsconfig.node.json', './tsconfig.app.json'],
      tsconfigRootDir: import.meta.dirname,
    },
  },
})
```

- Replace `tseslint.configs.recommended` to `tseslint.configs.recommendedTypeChecked` or `tseslint.configs.strictTypeChecked`
- Optionally add `...tseslint.configs.stylisticTypeChecked`
- Install [eslint-plugin-react](https://github.com/jsx-eslint/eslint-plugin-react) and update the config:

```js
// eslint.config.js
import react from 'eslint-plugin-react'

export default tseslint.config({
  // Set the react version
  settings: { react: { version: '18.3' } },
  plugins: {
    // Add the react plugin
    react,
  },
  rules: {
    // other rules...
    // Enable its recommended rules
    ...react.configs.recommended.rules,
    ...react.configs['jsx-runtime'].rules,
  },
})
```
