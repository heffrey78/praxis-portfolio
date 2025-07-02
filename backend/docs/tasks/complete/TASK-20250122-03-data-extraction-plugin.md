# TASK-20250122-03 - Data Extraction Plugin
Status: COMPLETE
Priority: MEDIUM
Assignee: COMPLETED
Created: 2025-01-22
Updated: 2025-01-22
Completed: 2025-01-22

## User Story
As a pipeline developer
I want to extract structured data from agent dialogue artifacts
So that I can process the collected information in subsequent steps

## Acceptance Criteria
- [ ] Create data extraction plugin in src/plugins/transform/data_extract/
- [ ] Read dialogue.json artifact from previous step
- [ ] Extract data based on configurable schema mapping
- [ ] Support simple key-value extraction from Q&A pairs
- [ ] Output structured data in specified format
- [ ] Handle missing or malformed dialogue gracefully
- [ ] Support both JSON and key-value output formats
- [ ] Create unit tests with 85%+ coverage

## Gherkin Scenarios
```gherkin
Feature: Data Extraction from Dialogue

Scenario: Extract data from complete dialogue
  Given a dialogue artifact with Q&A pairs
  And extraction config mapping questions to fields
  When the extraction plugin runs
  Then it produces structured data output
  And all mapped fields are populated
  And the output follows the specified schema

Scenario: Handle missing dialogue artifact
  Given no dialogue.json artifact exists
  When the extraction plugin runs
  Then it raises a clear error message
  And suggests checking previous step output

Scenario: Extract with partial matches
  Given a dialogue with some unmapped questions
  And extraction config for subset of questions
  When the extraction plugin runs
  Then it extracts available data
  And sets null for missing fields
  And logs unmapped questions as warnings
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test dialogue loading from artifacts
- [ ] Test extraction with exact matches
- [ ] Test extraction with fuzzy matching
- [ ] Test various output formats
- [ ] Test error handling for missing data
- [ ] Test schema validation

### Integration Tests
- [ ] Full pipeline with agent -> extraction
- [ ] Various dialogue formats
- [ ] Large dialogue handling
- [ ] Connection to downstream steps

### Manual Testing Checklist
- [ ] Run with sample dialogue artifact
- [ ] Verify extracted data accuracy
- [ ] Test with missing fields
- [ ] Check output format options
- [ ] Verify error messages helpful

## Behavioral Contract

### Plugin Interface
```python
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional, Literal

class DataExtractInput(BaseModel):
    """Input from agent dialogue step."""
    dialogue: Optional[List[Dict[str, str]]] = Field(
        None,
        description="Q&A dialogue from agent"
    )

class DataExtractConfig(BaseModel):
    """Configuration for data extraction."""
    
    # Extraction mapping
    field_mapping: Dict[str, str] = Field(
        ...,
        description="Map question patterns to output fields"
    )
    
    # Example: {
    #   "name": "What is your name?",
    #   "address": "What is your address?",
    #   "email": "What is your email?"
    # }
    
    output_format: Literal["json", "key_value", "yaml"] = Field(
        default="json",
        description="Output format for extracted data"
    )
    
    fuzzy_match: bool = Field(
        default=True,
        description="Use fuzzy matching for questions"
    )
    
    match_threshold: float = Field(
        default=0.8,
        description="Similarity threshold for fuzzy matching"
    )
    
    default_values: Optional[Dict[str, Any]] = Field(
        None,
        description="Default values for missing fields"
    )

class DataExtractOutput(BaseModel):
    """Extracted structured data."""
    
    extracted_data: Dict[str, Any] = Field(
        ...,
        description="Extracted key-value pairs"
    )
    
    extraction_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Metadata about extraction process"
    )
    
    # For downstream compatibility
    text: Optional[str] = Field(
        None,
        description="Formatted output as text"
    )

class DataExtractPlugin(PluginBase):
    """Extract structured data from dialogue."""
    
    InputModel = DataExtractInput
    OutputModel = DataExtractOutput
    ConfigModel = DataExtractConfig
    
    async def run(self, inputs: DataExtractInput, context: PipelineContext) -> DataExtractOutput:
        """Extract data from dialogue artifact."""
        config = DataExtractConfig(**self.config)
        
        # Load dialogue from artifact if not in input
        dialogue = inputs.dialogue
        if not dialogue:
            dialogue = self._load_dialogue_artifact(context)
        
        # Extract data based on mapping
        extracted = {}
        metadata = {
            "total_questions": len(dialogue),
            "mapped_fields": 0,
            "unmapped_questions": []
        }
        
        # Build Q&A lookup
        qa_map = {q["question"]: q["answer"] for q in dialogue}
        
        # Extract each field
        for field_name, question_pattern in config.field_mapping.items():
            value = self._extract_field(
                qa_map, 
                question_pattern,
                config.fuzzy_match,
                config.match_threshold
            )
            
            if value is not None:
                extracted[field_name] = value
                metadata["mapped_fields"] += 1
            elif config.default_values and field_name in config.default_values:
                extracted[field_name] = config.default_values[field_name]
        
        # Format output
        text_output = self._format_output(extracted, config.output_format)
        
        # Save as artifact
        context.save_artifact(f"extracted_data.{config.output_format}", text_output)
        
        return DataExtractOutput(
            extracted_data=extracted,
            extraction_metadata=metadata,
            text=text_output
        )
```

### Extraction Logic
```python
def _extract_field(
    self,
    qa_map: Dict[str, str],
    question_pattern: str,
    fuzzy_match: bool,
    threshold: float
) -> Optional[str]:
    """Extract field value from Q&A map."""
    # Exact match first
    if question_pattern in qa_map:
        return qa_map[question_pattern]
    
    # Fuzzy match if enabled
    if fuzzy_match:
        from difflib import SequenceMatcher
        best_match = None
        best_score = 0
        
        for question in qa_map:
            score = SequenceMatcher(None, question_pattern.lower(), question.lower()).ratio()
            if score > best_score and score >= threshold:
                best_score = score
                best_match = question
        
        if best_match:
            return qa_map[best_match]
    
    return None

def _format_output(self, data: Dict[str, Any], format: str) -> str:
    """Format extracted data as text."""
    if format == "json":
        return json.dumps(data, indent=2)
    elif format == "yaml":
        import yaml
        return yaml.dump(data, default_flow_style=False)
    elif format == "key_value":
        return "\n".join(f"{k}={v}" for k, v in data.items())
```

## Parent/Sub Tasks
- Parent Task: None (independent transform plugin)
- Related: TASK-20250122-01-minimal-agent-plugin (produces input)

## Cross-Task Validation
- Must read dialogue artifacts from agent plugin
- Must handle both input connection and artifact loading
- Output format must work with shell plugin echo
- Should preserve data types where possible

## Implementation Details

### File Structure
```
src/plugins/transform/data_extract/
├── __init__.py
├── models.py (Pydantic models)
├── plugin.py (Main implementation)
└── README.md (Usage examples)
```

### Example Pipeline Usage
```yaml
steps:
  - name: collect_info
    plugin: agent
    config:
      questions:
        - "What is your name?"
        - "What is your address?"
  
  - name: extract_data
    plugin: data_extract
    depends_on: [collect_info]
    config:
      field_mapping:
        name: "What is your name?"
        address: "What is your address?"
      output_format: json
  
  - name: display_result
    plugin: shell_command
    depends_on: [extract_data]
    config:
      command: "echo 'Extracted Data:' && cat ${extract_data.text}"
```

## Notes
- Keep extraction logic simple for MVP
- Future: Support for complex extraction patterns
- Future: Integration with LLM for intelligent extraction
- Consider supporting CSV output format
- May want to support nested field extraction 