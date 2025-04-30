# Praxis Pipeline Development Guide

This directory contains pipeline definitions for the Praxis system. Pipelines define sequence of processing steps that transform inputs into useful outputs.

## Table of Contents
- [Pipeline Structure](#pipeline-structure)
- [Field Connections](#field-connections)
- [Common Issues and Solutions](#common-issues-and-solutions)
- [Example Pipeline](#example-pipeline)
- [Best Practices](#best-practices)
- [Running a Pipeline](#running-a-pipeline)

## Pipeline Structure

Every pipeline is defined by a YAML file with the following structure:

```yaml
id: "pipeline_id"                  # Unique identifier for the pipeline
name: "Pipeline Name"              # Human-readable name
description: "Pipeline description" # Optional description

params:                            # Input parameters the user will provide
  - name: parameter_name
    required: true|false
    description: "Parameter description"
    type: string|number|boolean
    default: default_value         # Optional

steps:                             # Processing steps in execution order
  - name: "step_name"              # Unique name within this pipeline
    plugin: "plugin_name"          # Name of the plugin to execute
    depends_on: []                 # List of steps that must complete first
    fail_on_error: true|false      # Whether to fail the pipeline if this step fails
    connections:                   # Explicit field mappings
      inputs:
        target_field: "${source_step.source_field}" # Map fields between steps
    config:                        # Plugin-specific configuration options
      option1: value1
      option2: value2
```

## Field Connections

One of the most important aspects of pipeline configuration is connecting outputs from one step to inputs of another step. Field connections control how data flows between steps.

### Connection Syntax

To connect a field from one step to another, use the following syntax in the `connections.inputs` section:

```yaml
connections:
  inputs:
    target_field: "${source_step.source_field}"
```

If the field name is the same in both steps, the connection may be automatically resolved. However, explicit connections are recommended to avoid errors.

### Example: Connecting Different Field Names

When a source step produces a field with a different name than the target step expects, explicit mapping is required:

```yaml
- name: "pdf_to_markdown"
  plugin: "pdf_to_markdown"
  
- name: "overview"
  plugin: "content_overview"
  depends_on: ["pdf_to_markdown"]
  connections:
    inputs:
      transcript: "${pdf_to_markdown.text}"  # Map 'text' output to 'transcript' input
```

This maps the `text` output from the `pdf_to_markdown` step to the `transcript` input expected by the `content_overview` plugin.

## Common Issues and Solutions

### "No compatible outputs found" Error

If you encounter an error like:
```
No compatible outputs found for step_name.field_name from dependency steps ['source_step']. 
```

This means the connection resolver cannot find a field with a compatible name or type. To fix:

1. Check the source step's outputs using `praxis plugin info source_plugin`
2. Check the target step's requirements using `praxis plugin info target_plugin`
3. Add an explicit field mapping in the `connections.inputs` section

### Pipeline Parameters

Parameters allow users to provide inputs when running a pipeline. Define them in the `params` section:

```yaml
params:
  - name: file_path
    required: true
    description: "Path to the input file"
    type: string
```

Access parameters in step connections using:
```yaml
connections:
  inputs:
    file_path: "${params.file_path}"
```

## Example Pipeline

Here's a minimal example of a pipeline that processes a PDF document:

```yaml
id: "pdf_analysis"
name: "PDF Analysis"
description: "Extracts and analyzes text from a PDF file"

params:
  - name: file_path
    required: true
    description: "Path to the PDF file"
    type: string

steps:
  - name: "pdf_to_markdown"
    plugin: "pdf_to_markdown"
    connections:
      inputs:
        file_path: "${params.file_path}"
    
  - name: "summarize"
    plugin: "content_summarize"
    depends_on: ["pdf_to_markdown"]
    connections:
      inputs:
        text: "${pdf_to_markdown.text}"
```

## Best Practices

1. **Explicit Field Connections**: Always explicitly define connections between steps, even if field names match.
2. **Step Dependencies**: Use `depends_on` to ensure steps execute in the correct order.
3. **Error Handling**: Set `fail_on_error: false` for non-critical steps that should not cause the entire pipeline to fail.
4. **Documentation**: Include detailed descriptions for parameters and steps to help users understand the pipeline.
5. **Testing**: Test pipelines with a variety of inputs to ensure they handle edge cases gracefully.

## Pipeline Documentation

For each pipeline, create a corresponding Markdown file that explains:
- The purpose of the pipeline
- Required and optional parameters
- The steps involved and their purpose
- Example usage commands

See [url_processor.md](./url_processor.md) for an example of comprehensive pipeline documentation.

## Running a Pipeline

Run a pipeline using the CLI:

```bash
pdm run praxis pipeline run pipeline_id --param key1=value1 --param key2=value2
```

Or interactively with:

```bash
pdm run praxis pipeline
```