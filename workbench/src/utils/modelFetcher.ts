// Model fetcher utility following the same pattern as pluginFetcher.ts

interface GQLModel {
  id: string;
}

interface ModelsGraphQLResponse {
  data: {
    models?: GQLModel[];
  };
  errors?: { message: string }[];
}

export const fetchModelsFromGraphQL = async (): Promise<string[]> => {
  const query = `
    query models {
      models {
        id
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: ModelsGraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.models) {
      console.error('GraphQL response missing data.models:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Extract model IDs
    const modelIds = result.data.models.map(model => model.id);
    console.log('[Model Fetcher] Fetched models:', modelIds);
    return modelIds;
  } catch (error) {
    console.error('Failed to fetch models from GraphQL:', error);
    // Return fallback models on error
    return ['gpt-4', 'gpt-3.5-turbo', 'claude-3'];
  }
};
