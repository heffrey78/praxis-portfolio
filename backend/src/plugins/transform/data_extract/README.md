# Data Extract Plugin

Extract structured data from text using AI based on JSON schemas.

## Overview

The Data Extract plugin uses AI providers (LLMs) to extract structured data from unstructured text based on a provided JSON schema. It's a simple, focused plugin that takes text input and a schema, then returns the extracted data that conforms to the schema.

## Features

- AI-powered data extraction using JSON schemas
- Simple input interface (content or text field)
- Mock mode for testing without AI provider
- Provider configuration passthrough
- Automatic markdown JSON cleanup

## Configuration

```yaml
config:
  # Required: JSON schema defining the structure to extract
  extraction_schema:
    type: object
    properties:
      name:
        type: string
      age:
        type: integer
      email:
        type: string
    required: ["name", "email"]
  
  # Optional: Output filename (default: extracted_data.json)
  output_artifact_filename: extracted_data.json
  
  # Optional: Mock mode for testing (default: false)
  mock_mode: false
  
  # Optional: AI provider configuration
  provider_config:
    model: gpt-4
    temperature: 0.3
    max_tokens: 2000
```

## Usage Examples

### Basic Extraction

```yaml
steps:
  - name: scrape_article
    plugin: web_scraper
    config:
      url: https://example.com/article
  
  - name: extract_data
    plugin: data_extract
    depends_on: [scrape_article]
    config:
      extraction_schema:
        type: object
        properties:
          title:
            type: string
          author:
            type: string
          date:
            type: string
          topics:
            type: array
            items:
              type: string
        required: ["title", "author"]
```

### Extract from Transcript

```yaml
steps:
  - name: transcribe_audio
    plugin: audio_transcribe
    config:
      audio_file: interview.mp3
  
  - name: extract_data
    plugin: data_extract
    depends_on: [transcribe_audio]
    config:
      extraction_schema:
        type: object
        properties:
          speaker_name:
            type: string
          key_points:
            type: array
            items:
              type: string
          sentiment:
            type: string
            enum: ["positive", "neutral", "negative"]
```

### Complex Schema Extraction

```yaml
- name: extract_invoice
  plugin: data_extract
  config:
    extraction_schema:
      type: object
      properties:
        invoice_number:
          type: string
        date:
          type: string
        customer:
          type: object
          properties:
            name:
              type: string
            address:
              type: string
        items:
          type: array
          items:
            type: object
            properties:
              description:
                type: string
              quantity:
                type: integer
              price:
                type: number
        total:
          type: number
      required: ["invoice_number", "date", "items", "total"]
```

### Mock Mode for Testing

```yaml
- name: test_extraction
  plugin: data_extract
  config:
    mock_mode: true
    extraction_schema:
      type: object
      properties:
        name:
          type: string
        age:
          type: integer
```

## Input/Output

### Input

The plugin accepts text input through either:
- `content` field - Primary text input
- `text` field - Alternative text input (used if content is not provided)

### Output

```python
{
    "extracted_data": {
        "name": "John Doe",
        "email": "john@example.com",
        "age": 30
    },
    "artifact_path": "artifacts/extracted_data.json"
}
```

### Artifacts

- `extracted_data.json` (or custom filename) - The extracted structured data

### Context Updates

- `extracted_data` - The extracted data dictionary is stored in context for downstream steps

## Schema Design Tips

1. **Use JSON Schema Standards**: Follow standard JSON schema specifications
2. **Be Specific**: Clear property names and descriptions help the AI understand what to extract
3. **Required Fields**: Only mark truly required fields to avoid extraction failures
4. **Use Enums**: For fields with limited valid values, use enum constraints
5. **Nested Objects**: The plugin handles complex nested structures well

## Error Handling

- **No Input Text**: Raises error if neither content nor text field is provided
- **Invalid JSON**: Raises error if AI response is not valid JSON
- **Provider Errors**: Wrapped and re-raised with context

## Testing

```bash
# Run with mock mode
pdm run praxis plugin run data_extract \
  --param content="John is 30 years old" \
  --config mock_mode=true \
  --config 'extraction_schema={"type":"object","properties":{"name":{"type":"string"},"age":{"type":"integer"}}}'

# Run with real provider
pdm run praxis plugin run data_extract \
  --param content="The invoice #12345 dated 2024-01-15 is for $500" \
  --config 'extraction_schema={"type":"object","properties":{"invoice_number":{"type":"string"},"date":{"type":"string"},"amount":{"type":"number"}}}'
```

## Provider Requirements

The plugin requires an AI provider that supports:
- Chat completion API with messages format
- System and user message roles
- Optional: JSON response format mode (will attempt to use if available)

Compatible with OpenAI, Anthropic, and other providers following similar APIs.