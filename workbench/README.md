# Workflow Workbench SPA

This project is a Single Page Application (SPA) built with React and TypeScript, using React Flow to create a visual workbench for building AI-powered workflows.

## Features

*   **Visual Workflow Building:** Drag and drop plugins onto a canvas to construct workflows.
*   **Plugin System:** Uses predefined plugins with specific input/output types.
*   **Type Compatibility:** Enforces connections based on compatible data types between plugins.
*   **Smart Builder (Optional):** Suggests compatible plugins based on the selected node.
*   **Data Fetching:** Loads plugin definitions from a GraphQL endpoint or uses hardcoded fallback data.
*   **Persistence:** Allows exporting workflows to YAML format and importing from YAML.

## Tech Stack

*   **Frontend:** React, TypeScript, Vite
*   **Visualization:** React Flow
*   **State Management:** Zustand (implied by `useWorkflowStore`)
*   **Styling:** Tailwind CSS

## Project Structure (Key Files/Folders)

```
├── public/
├── src/
│   ├── components/      # UI Components (PluginPanel, PluginNode, Modals, etc.)
│   ├── data/            # Data files (e.g., hardcodedPlugins.ts)
│   ├── store/           # State management (Zustand store)
│   ├── types.ts         # Core TypeScript types (Plugin, Node, Edge, etc.)
│   ├── utils/           # Utility functions (converters, fetchers, etc.)
│   ├── App.tsx          # Main application component (WorkflowBuilder)
│   └── main.tsx         # Application entry point
├── .env               # Environment variables configuration
├── index.html         # HTML entry point
├── package.json       # Project dependencies and scripts
├── README.md          # This file
├── tsconfig.json      # TypeScript configuration
└── vite.config.ts     # Vite configuration
```

## Getting Started

### Prerequisites

*   Node.js (v18 or later recommended)
*   npm or yarn
*   (Optional) A running GraphQL server at `http://localhost:8080/graphql` providing the `plugins` query.

### Installation

1.  Clone the repository:
    ```bash
    git clone <repository-url>
    cd <repository-directory>
    ```
2.  Install dependencies:
    ```bash
    npm install
    # or
    yarn install
    ```

### Running the Development Server

```bash
npm run dev
# or
yarn dev
```

This will start the Vite development server, typically available at `http://localhost:5173`.

## Configuration

### Plugin Data Source

The application can fetch plugin definitions from a GraphQL endpoint or use hardcoded data for development/fallback purposes.

This behavior is controlled by the `VITE_USE_GRAPHQL_DATA` environment variable in the `.env` file located in the project root:

*   **`VITE_USE_GRAPHQL_DATA=true`**: (Default) The application will attempt to fetch plugin data from `http://localhost:8080/graphql`. If the fetch fails or returns no data, it will fall back to the hardcoded data.
*   **`VITE_USE_GRAPHQL_DATA=false`**: The application will use the hardcoded plugin data defined in `src/data/hardcodedPlugins.ts`.

**Note:** After changing the `.env` file, you might need to restart the development server for the changes to take effect.

## Building for Production

```bash
npm run build
# or
yarn build
```

This command bundles the application for production into the `dist/` directory.

## Contributing

(Add contribution guidelines if applicable) 