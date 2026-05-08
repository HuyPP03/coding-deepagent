#!/usr/bin/env python3
"""Analyze a Python traceback to identify the root cause.

Usage:
    python analyze_traceback.py traceback.txt
    echo "Traceback..." | python analyze_traceback.py --stdin
"""

import re
import sys
from pathlib import Path


def parse_traceback(text: str) -> list[dict]:
    """Parse a traceback into structured entries."""
    entries = []
    lines = text.strip().split("\n")

    pattern = re.compile(r'^\s*File\s+"([^"]+)",\s+line\s+(\d+),\s+in\s+(\w+)')
    error_pattern = re.compile(r'^(\w+(?:Error|Exception|Warning)):\s*(.*)')

    for i, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            filepath, lineno, funcname = match.groups()
            code_line = ""
            # The next line is typically the code line
            if i + 1 < len(lines):
                code_line = lines[i + 1].strip()
            entries.append({
                "file": filepath,
                "line": int(lineno),
                "function": funcname,
                "code": code_line,
            })

    # Find error type and message
    error_type = ""
    error_message = ""
    for line in reversed(lines):
        match = error_pattern.match(line)
        if match:
            error_type = match.group(1)
            error_message = match.group(2)
            break

    return entries, error_type, error_message


def analyze(entries: list[dict], error_type: str, error_message: str) -> str:
    """Generate analysis of the traceback."""
    if not entries:
        return "No traceback entries found."

    report = ["## Traceback Analysis\n"]
    report.append(f"**Error:** {error_type}: {error_message}\n")

    # Most likely culprit: the deepest frame in user code
    user_entries = [e for e in entries if "site-packages" not in e["file"]]
    if user_entries:
        culprit = user_entries[-1]
        report.append(f"**Likely culprit:** {culprit['file']}:{culprit['line']} in `{culprit['function']}()`")
        if culprit["code"]:
            report.append(f"```python\n{culprit['code']}\n```")
    else:
        # Fallback to last entry
        culprit = entries[-1]
        report.append(f"**Likely culprit:** {culprit['file']}:{culprit['line']} in `{culprit['function']}()`")

    # Common error patterns
    report.append("\n### Suggestions\n")
    error_lower = error_type.lower()

    if "attribute" in error_lower:
        report.append("- Check if the object is `None` before accessing attributes")
        report.append("- Verify the object type and available attributes")
    elif "type" in error_lower:
        report.append("- Check the types of variables at the error location")
        report.append("- Look for unexpected `None` values")
    elif "key" in error_lower:
        report.append("- The dictionary key may not exist; use `.get()` with a default")
        report.append("- Check if the dict structure matches expectations")
    elif "index" in error_lower:
        report.append("- Check array/list bounds; index may be out of range")
        report.append("- Verify the length of the collection before indexing")
    elif "import" in error_lower or "module" in error_lower:
        report.append("- Check if the module is installed and available")
        report.append("- Verify the import path is correct")
    elif "value" in error_lower:
        report.append("- The value passed may be invalid for the operation")
        report.append("- Check input validation and type conversion")
    elif "file" in error_lower:
        report.append("- Check if the file exists and the path is correct")
        report.append("- Verify file permissions and encoding")
    elif "connection" in error_lower:
        report.append("- Check network connectivity and service availability")
        report.append("- Verify hostnames, ports, and credentials")

    report.append("\n### Full Stack Trace\n")
    for entry in entries:
        report.append(f"  {entry['file']}:{entry['line']} in {entry['function']}()")

    return "\n".join(report)


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == "--stdin":
            text = sys.stdin.read()
        else:
            text = Path(sys.argv[1]).read_text()
    else:
        text = sys.stdin.read()

    entries, error_type, error_message = parse_traceback(text)
    report = analyze(entries, error_type, error_message)
    print(report)


if __name__ == "__main__":
    main()