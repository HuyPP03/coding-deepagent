"""Prompt templates for dynamic prompt generation.

Provides a simple template engine for building prompts with
variable substitution and conditional sections.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PromptTemplate:
    """A reusable prompt template with variable substitution.

    Supports {variable} placeholders and conditional sections
    wrapped in {% if variable %}...{% endif %} blocks.
    """

    name: str
    template: str

    def render(self, **variables: Any) -> str:
        """Render the template with the given variables.

        Args:
            **variables: Key-value pairs for substitution.

        Returns:
            Rendered template string.
        """
        result = self.template

        # Handle {% if var %}...{% endif %} blocks
        import re

        def replace_conditional(match: re.Match) -> str:
            var_name = match.group(1).strip()
            body = match.group(2)
            if variables.get(var_name):
                return body
            return ""

        result = re.sub(
            r"\{%\s*if\s+(\w+)\s*%\}(.*?)\{%\s*endif\s*%\}",
            replace_conditional,
            result,
            flags=re.DOTALL,
        )

        # Handle {variable} substitution
        for key, value in variables.items():
            result = result.replace(f"{{{key}}}", str(value))

        return result


# Pre-defined templates for common scenarios

CODE_REVIEW_TEMPLATE = PromptTemplate(
    name="code_review",
    template="""## Code Review Request

Please review the following changes for {project_name}.

### Context
{context}

### Changes
{changes}

### Review Criteria
- Correctness: Does the code solve the stated problem?
- Security: Any vulnerabilities or injection risks?
- Performance: Any performance concerns?
- Maintainability: Is the code readable and well-structured?
- Testing: Are edge cases covered?

{% if additional_notes %}
### Additional Notes
{additional_notes}
{% endif %}""",
)

BUG_REPORT_TEMPLATE = PromptTemplate(
    name="bug_report",
    template="""## Bug Report

**Title:** {title}
**Severity:** {severity}

### Description
{description}

### Steps to Reproduce
{steps}

### Expected Behavior
{expected}

### Actual Behavior
{actual}

### Environment
{environment}

{% if traceback %}
### Traceback
```
{traceback}
```
{% endif %}""",
)

TIP_TEMPLATE = PromptTemplate(
    name="tip",
    template="""## Task Instruction Pack: {tip_name}

**TIP ID:** {tip_id}
**REQ-ID:** {req_id}
**Blueprint:** {blueprint_ref}
**Concurrency:** {concurrency}

### Description
{description}

### Acceptance Criteria
{acceptance_criteria}

### Files to Modify
{files_to_modify}

{% if test_files %}
### Tests
{test_files}
{% endif %}

{% if forbidden_actions %}
### FORBIDDEN Actions
{forbidden_actions}
{% endif %}

### Instructions
1. Read the relevant files listed above.
2. Implement the described changes.
3. Run tests to verify correctness.
4. Report completion with a summary of changes.""",
)
