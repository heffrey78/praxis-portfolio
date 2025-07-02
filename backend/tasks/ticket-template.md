
## Ticket Template

### Header Format
```
# [TASK|BUG]-{YYYYMMDD}-{NN} - {Title}
Status: [ACTIVE|COMPLETE|BACKLOG|ARCHIVE]
Priority: [HIGH|MEDIUM|LOW]
Assignee: {Name}
Created: {YYYY-MM-DD}
Updated: {YYYY-MM-DD}
```

### Required Sections

#### User Story
# Requirements Brief: [Feature/Task Name]

## Problem Statement
**Current Situation**: [What's happening now that's problematic]
**Desired Outcome**: [What we want to achieve]
**Impact of Not Solving**: [Consequences of inaction]

## User Context
**Primary User Persona**:
- Role: [e.g., Developer, End User, Admin]
- Technical Level: [Novice/Intermediate/Expert]
- Use Frequency: [Daily/Weekly/Occasional]
- Key Pain Points: [Specific frustrations]

**Secondary Users**: [Others affected]

## Business Requirements
**Strategic Alignment**: [How this supports company goals]
**Success Metrics**:
- Quantitative: [e.g., 20% reduction in support tickets]
- Qualitative: [e.g., improved user satisfaction]
**ROI Justification**: [Expected return/benefit]

## Functional Requirements
**Core Functionality**:
1. [Primary feature requirement]
2. [Secondary feature requirement]

**User Journey**:
- Entry Point: [How users discover/access this]
- Key Actions: [What users need to do]
- Exit Point: [Successful completion state]

## Technical Context
**Integration Points**: [Systems/APIs this touches]
**Data Requirements**: [What data is needed/generated]
**Performance Expectations**: [Load time, response time]
**Security Requirements**: [Auth, data protection needs]

## Constraints & Dependencies
**Technical Constraints**: [Platform limitations, tech stack]
**Timeline**: [Deadline, milestones]
**Dependencies**: [Other tasks/teams/systems]
**Resource Constraints**: [Team availability, budget]

## Acceptance Criteria Seeds
**Must Have**:
- [ ] [Critical requirement 1]
- [ ] [Critical requirement 2]

**Should Have**:
- [ ] [Important but not critical]

**Could Have**:
- [ ] [Nice to have if time permits]

## Risk Assessment
**Technical Risks**: [What could go wrong technically]
**User Risks**: [Negative user impact possibilities]
**Mitigation Strategies**: [How to prevent/handle risks]

## Open Questions
- [ ] [Unresolved question 1]
- [ ] [Unresolved question 2]


```
As a [user type]
I want [functionality]  
So that [benefit/value]
```

#### Acceptance Criteria
- Clear, testable conditions
- Use "Given/When/Then" format when appropriate
- Include edge cases and error scenarios
- Performance requirements for multi-threaded operations
- Security validation requirements
- Container deployment validation

#### Gherkin Scenarios (When Appropriate)
```gherkin
Feature: {Feature Name}

Scenario: {Scenario Name}
  Given {precondition}
  When {action}
  Then {expected result}
```

#### Testing & Validation Steps
- Unit test requirements (Python testing framework)
- Integration test scenarios  
- Manual testing checklist
- Performance criteria (concurrent operations)
- Security considerations (enterprise security standards)
- Container and Kubernetes deployment tests
- Multi-process coordination tests

#### Behavioral Contract
- Define the complete interface contract including:
  - All inputs (parameters, headers, body formats)
  - All outputs (success responses, error responses, status codes)
  - State transitions and side effects
  - Integration points with other components
- Specify invariants that must hold across all scenarios
- Document assumptions and constraints

#### Parent/Sub Tasks
- Parent Task: Link to parent ticket
- Sub Tasks: List of dependent work items
- Dependencies: External blockers or prerequisites

#### Cross-Task Validation
- Identify all interfaces this task exposes or consumes
- List integration points with other tasks
- Define shared data structures and conventions
- Specify compatibility requirements
- Document any breaking changes to existing interfaces
