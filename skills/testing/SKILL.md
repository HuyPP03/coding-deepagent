---
name: testing
description: Write and improve unit tests, integration tests, and test suites. Activate when the user asks to write tests, add test coverage, improve tests, or set up testing infrastructure.
license: MIT
compatibility: Requires read_file, write_file, execute tools
metadata:
  author: agent-os
  version: "1.0"
allowed-tools: read_file, write_file, execute, web_search
---

# Testing

## Overview

This skill provides guidance for writing effective tests:
unit tests, integration tests, test organization, and test quality.

## When to Use

Activate when:
- User asks to "write tests", "add tests", or "add test coverage"
- New code has been written and needs tests
- Bug fix needs a regression test
- User asks to "improve tests" or "fix flaky tests"
- Setting up testing infrastructure for a project

## Instructions

### 1. Understand What to Test

- Read the target code to understand its behavior and edge cases
- Identify the public API surface — test the interface, not implementation
- Determine which paths need coverage: happy path, error cases, boundary values

### 2. Choose the Right Test Type

- **Unit Tests**: Test a single function/class in isolation. Fast, no external dependencies.
- **Integration Tests**: Test multiple components together. May use real databases, APIs.
- **End-to-End Tests**: Test the full user workflow. Slow, brittle. Use sparingly.

### 3. Write the Tests

Follow the AAA pattern (Arrange, Act, Assert):

```python
def test_example():
    # Arrange — set up test fixtures and inputs
    user = User(name="test", age=25)

    # Act — call the function under test
    result = user.can_vote()

    # Assert — verify the expected outcome
    assert result is True
```

### 4. Test Quality Checklist

- [ ] Each test tests ONE thing (single responsibility)
- [ ] Test names describe the scenario: `test_<function>_<scenario>_<expected_result>`
- [ ] Tests are deterministic (no flaky tests — no random, no time-dependent)
- [ ] Edge cases are covered: empty input, null/None, max/min values, boundary conditions
- [ ] Error cases are tested: invalid input should raise appropriate exceptions
- [ ] Tests are independent (no shared mutable state between tests)

### 5. Run and Verify

- Run the test suite: `!`python -m pytest tests/ -v``
- Ensure all tests pass (green)
- Check code coverage: `!`python -m pytest tests/ --cov=src --cov-report=term``
- Aim for >80% coverage on new code, 100% on critical paths

## Test Anti-Patterns to Avoid

- **Testing implementation details**: Test behavior, not internal state
- **Over-mocking**: Mock only external boundaries, not internal collaborators
- **Testing the framework**: Don't test that pytest/django/fastapi works
- **Copy-pasted tests**: If tests are identical, parameterize them
- **Assertion-free tests**: Every test must have at least one meaningful assertion

## Supporting Files

- `assets/test_template.py` — Reusable pytest test template
