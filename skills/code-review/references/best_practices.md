# Code Review Best Practices

## Python

### Correctness
- Check for mutable default arguments (`def func(items=[])`)
- Verify exception handling doesn't swallow critical errors
- Check for off-by-one errors in loop ranges
- Ensure async code uses proper `await` and `async with` patterns

### Security
- No hardcoded secrets (API keys, passwords, tokens)
- SQL queries use parameterized statements, not string formatting
- File paths are sanitized to prevent path traversal
- User input is validated before processing

### Performance
- Avoid N+1 queries in database access
- Use generators for large datasets instead of materializing lists
- Check for unnecessary copies of large data structures
- Use appropriate data structures (set for membership, dict for lookup)

### Maintainability
- Function names should be verbs (`get_user`, not `user`)
- Maximum function length: 50 lines
- Maximum class length: 300 lines
- Type hints on all public APIs

## JavaScript/TypeScript

### Correctness
- Check for undefined/null access
- Verify Promise handling (no unhandled rejections)
- Check for `this` binding issues in callbacks

### Security
- No `eval()` or `new Function()`
- Sanitize DOM content to prevent XSS
- Use HTTPS for external requests

### Performance
- Avoid excessive re-renders in React components
- Use debouncing for input handlers
- Lazy load modules when possible

## General

### Testing
- Tests should be independent (no shared state)
- Mock external services, not internal functions
- Cover happy path, error cases, and edge cases

### Git
- Commits should be atomic (one logical change per commit)
- Commit messages in imperative mood ("Add feature", not "Added feature")
- No generated files in commits
