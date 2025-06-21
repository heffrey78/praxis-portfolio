# TASK-20250121-13 - OpenTelemetry Integration
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer and operator of Praxis
I want comprehensive observability through OpenTelemetry
So that I can debug issues, monitor performance, and provide real-time insights to users

## Acceptance Criteria
- [ ] Remove all existing logging infrastructure (python-json-logger, custom loggers)
- [ ] Implement OTEL SDK initialization with configurable exporters
- [ ] Instrument critical paths first (pipeline execution, plugin runs)
- [ ] Add comprehensive instrumentation for all identified surfaces
- [ ] Support both local development (console/Jaeger) and production (OTLP) modes
- [ ] Configuration via environment variables (.env files)
- [ ] Docker-compose stack with full observability tools (Collector, Jaeger, Grafana)
- [ ] Automatic PII redaction for sensitive fields
- [ ] Tenant isolation support via resource attributes
- [ ] Real-time trace streaming capability for future GUI
- [ ] Performance impact < 5% on pipeline execution
- [ ] Zero telemetry data loss during high load

## Gherkin Scenarios
```gherkin
Feature: OpenTelemetry Observability

Scenario: Pipeline execution tracing
  Given OTEL is configured with console exporter
  When I run "pdm run praxis pipeline run youtube-to-summary"
  Then I see a parent span for the pipeline run
  And I see child spans for each plugin execution
  And span attributes include dag.node.name and dag.node.type
  And no PII data appears in any span

Scenario: Local development with Jaeger
  Given docker-compose stack is running with Jaeger
  When I run a pipeline with OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
  Then traces appear in Jaeger UI at http://localhost:16686
  And I can see the full trace waterfall
  And all spans are properly linked

Scenario: Multi-tenant isolation
  Given OTEL is configured with tenant.id resource attribute
  When pipelines run for different tenants
  Then each trace has the correct tenant.id attribute
  And traces can be filtered by tenant in the observability backend

Scenario: Real-time trace streaming
  Given OTEL is configured with streaming exporter
  When a pipeline is executing
  Then span events are emitted in near real-time
  And a future GUI could subscribe to these events
  And show live execution progress
```

## Testing & Validation Steps

### Unit Tests
- [ ] OTEL initialization with various configurations
- [ ] Span creation and attribute setting
- [ ] PII redaction in span attributes
- [ ] Context propagation across async boundaries
- [ ] Exporter configuration validation

### Integration Tests
- [ ] Full pipeline execution with tracing
- [ ] Trace propagation through MCP calls
- [ ] Agent conversation tracing
- [ ] Multi-tenant trace isolation
- [ ] Performance benchmarks with/without OTEL

### Manual Testing Checklist
- [ ] Run pipeline with console exporter - traces visible in logs
- [ ] Run pipeline with Jaeger - traces visible in UI
- [ ] Verify no PII in traces (API keys, user content)
- [ ] Test with missing OTEL configuration - graceful fallback
- [ ] High load test - no trace data loss
- [ ] Memory usage monitoring during long pipelines

## Behavioral Contract

### OTEL SDK Initialization
Create `src/telemetry/otel.py`:
```python
import os
from typing import Optional, Dict, Any
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.trace import Status, StatusCode

def init_telemetry(
    service_name: str = "praxis",
    service_version: Optional[str] = None,
    deployment_environment: Optional[str] = None,
    tenant_id: Optional[str] = None
) -> None:
    """Initialize OpenTelemetry with appropriate exporters and processors."""
    
    # Build resource attributes
    resource_attributes = {
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.SERVICE_VERSION: service_version or "unknown",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: deployment_environment or "local",
    }
    
    # Add tenant isolation if provided
    if tenant_id:
        resource_attributes["tenant.id"] = tenant_id
    
    # Add custom Praxis attributes
    resource_attributes["praxis.instance.id"] = os.getenv("PRAXIS_INSTANCE_ID", "local")
    
    resource = Resource.create(resource_attributes)
    
    # Create tracer provider
    provider = TracerProvider(resource=resource)
    
    # Configure exporters based on environment
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        # Production mode - OTLP exporter
        exporter = OTLPSpanExporter(
            endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"),
            insecure=os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "false").lower() == "true"
        )
    else:
        # Development mode - Console exporter
        exporter = ConsoleSpanExporter()
    
    # Add span processor with batching
    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)
    
    # Set global tracer provider
    trace.set_tracer_provider(provider)
```

### Pipeline Execution Tracing
Instrument `src/core/dag_executor.py`:
```python
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

tracer = trace.get_tracer("praxis.pipeline")

async def execute(self, context: PipelineContext) -> None:
    """Execute the pipeline with OTEL tracing."""
    with tracer.start_as_current_span(
        "pipeline.run",
        attributes={
            "pipeline.id": context.id,
            "pipeline.name": context.name,
            "dag.node.count": len(self.steps),
        }
    ) as span:
        try:
            # Existing execution logic
            await self._execute_steps(context)
            span.set_status(Status(StatusCode.OK))
        except Exception as e:
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            raise

async def _execute_step(self, step: Step, context: PipelineContext) -> None:
    """Execute a single step with tracing."""
    with tracer.start_as_current_span(
        f"step.{step.plugin}",
        attributes={
            "dag.node.id": step.name,
            "dag.node.type": step.plugin,
            "dag.node.critical": step.critical,
        }
    ) as span:
        # Existing step execution logic
        pass
```

### PII Redaction
Create `src/telemetry/sanitizer.py`:
```python
import re
from typing import Dict, Any

# Patterns for sensitive data
SENSITIVE_PATTERNS = {
    "api_key": re.compile(r'(api[_-]?key|apikey)[\s]*[:=][\s]*["\']?([^"\'\s]+)', re.I),
    "password": re.compile(r'(password|passwd|pwd)[\s]*[:=][\s]*["\']?([^"\'\s]+)', re.I),
    "token": re.compile(r'(token|bearer)[\s]*[:=][\s]*["\']?([^"\'\s]+)', re.I),
    "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
}

def sanitize_attributes(attributes: Dict[str, Any]) -> Dict[str, Any]:
    """Remove or redact PII from span attributes."""
    sanitized = {}
    
    for key, value in attributes.items():
        if isinstance(value, str):
            # Check if key name suggests sensitive data
            if any(sensitive in key.lower() for sensitive in ["key", "token", "password", "secret"]):
                sanitized[key] = "[REDACTED]"
                continue
            
            # Check value against patterns
            for pattern_name, pattern in SENSITIVE_PATTERNS.items():
                if pattern.search(value):
                    sanitized[key] = f"[REDACTED-{pattern_name}]"
                    break
            else:
                sanitized[key] = value
        else:
            sanitized[key] = value
    
    return sanitized
```

### Docker Compose Stack
Create `deploy/docker-compose.otel.yml`:
```yaml
version: '3.8'

services:
  # OpenTelemetry Collector
  otel-collector:
    image: otel/opentelemetry-collector-contrib:latest
    command: ["--config=/etc/otel-collector.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otel-collector.yaml
    ports:
      - "4317:4317"   # OTLP gRPC
      - "4318:4318"   # OTLP HTTP
      - "8888:8888"   # Prometheus metrics
    depends_on:
      - jaeger
      - prometheus

  # Jaeger for traces
  jaeger:
    image: jaegertracing/all-in-one:latest
    ports:
      - "16686:16686" # Jaeger UI
      - "14250:14250" # gRPC

  # Prometheus for metrics
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"

  # Grafana for dashboards
  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - ./grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./grafana/datasources:/etc/grafana/provisioning/datasources
```

## Parent/Sub Tasks
- Parent Task: None (standalone infrastructure task)
- Sub Tasks:
  1. Phase 1: Core OTEL setup and critical path instrumentation
  2. Phase 2: Comprehensive instrumentation of all surfaces
  3. Phase 3: Real-time streaming implementation
  4. Phase 4: Performance optimization and sampling strategies

## Cross-Task Validation
- Ensure all async operations properly propagate context
- Validate trace continuity across service boundaries
- Test with high concurrency to ensure trace integrity
- Verify PII redaction doesn't break trace correlation

## Implementation Details

### Phase 1: Core Setup & Critical Paths
1. Remove existing logging:
   - Remove `python-json-logger` from pyproject.toml
   - Remove `src/logger.py` and all custom logging
   - Replace with OTEL logging bridge

2. Add OTEL dependencies:
   ```toml
   [project.dependencies]
   "opentelemetry-api>=1.28.0"
   "opentelemetry-sdk>=1.28.0"
   "opentelemetry-instrumentation>=0.49b0"
   "opentelemetry-instrumentation-fastapi>=0.49b0"
   "opentelemetry-instrumentation-httpx>=0.49b0"
   "opentelemetry-instrumentation-sqlalchemy>=0.49b0"
   "opentelemetry-instrumentation-aiohttp>=0.49b0"
   "opentelemetry-exporter-otlp>=1.28.0"
   "opentelemetry-semantic-conventions>=0.49b0"
   ```

3. Instrument critical paths:
   - Pipeline execution (DAGExecutor)
   - Plugin execution (PluginInvoker)
   - API endpoints (automatic with FastAPI instrumentation)

### Phase 2: Comprehensive Instrumentation
1. Agent system:
   - Conversation turns
   - Tool calls
   - MCP communication

2. Data operations:
   - Artifact manager
   - Task manager
   - Cache operations

3. External services:
   - AI provider calls
   - Webhook processing

### Phase 3: Real-time Streaming
1. Implement custom span processor for streaming
2. Add WebSocket/SSE endpoint for trace events
3. Design event schema for GUI consumption

### Environment Variables
```env
# OTEL Configuration
OTEL_SERVICE_NAME=praxis
OTEL_SERVICE_VERSION=1.0.0
OTEL_DEPLOYMENT_ENVIRONMENT=local
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_EXPORTER_OTLP_INSECURE=true
OTEL_TRACES_EXPORTER=otlp  # or "console" for development
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp

# Praxis-specific
PRAXIS_INSTANCE_ID=local-dev
PRAXIS_TENANT_ID=default  # For multi-tenancy
PRAXIS_TRACE_SAMPLING_RATE=1.0  # 1.0 = 100% sampling
PRAXIS_ENABLE_TRACE_STREAMING=false
```

## Notes
- Start with 100% sampling, optimize later based on volume
- Use semantic conventions for all standard attributes
- Custom attributes should use "praxis." namespace
- Consider using baggage for tenant context propagation
- Plan for trace data retention policies in production
- Real-time streaming should be optional to avoid overhead