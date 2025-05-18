# Bash commands
- `npm run dev`: Start the development server
- `npm run build`: Build the project
- `npm run lint`: Lint the project files
- `npm run lint:fix`: Lint and automatically fix project files
- `npm run format`: Format code using Prettier
- `npm run test`: Run tests
- `npm run typecheck`: Run the TypeScript typechecker

# Core Files
- `src/App.tsx`: Main application component
- `src/main.tsx`: Application entry point
- `src/index.css`: Global styles
- `package.json`: Project dependencies and scripts
- `vite.config.ts`: Vite configuration (if present)
- `.mcp.json`: MCP server configurations

# Code style
- Use ES modules (import/export) syntax.
- Destructure imports when possible (e.g., `import { foo } from 'bar'`).
- Follow existing linting and formatting rules.

# Workflow
- Run `npm run typecheck` and `npm run lint` after making significant code changes.
- Prefer running single tests or specific test files for better performance during development. 