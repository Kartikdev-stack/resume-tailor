"""
latex_tools.py — Pure-Python LaTeX file operations (no MCP protocol overhead).
Reuses the same logic as latex_server.py but as regular functions callable by the agent.
"""
import re
from pathlib import Path
from typing import List, Optional, Dict, Any


def read_latex(file_path: str) -> str:
    """Read and return the content of a LaTeX file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"LaTeX file not found: {file_path}")
    return path.read_text(encoding="utf-8")


def write_latex(file_path: str, content: str) -> None:
    """Write content to a LaTeX file."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def edit_latex(file_path: str, operation: str, new_text: str,
               search_text: Optional[str] = None,
               line_number: Optional[int] = None) -> Dict[str, Any]:
    """
    Edit a LaTeX file with various operations.
    Returns {"success": bool, "message": str, "old_content": str, "new_content": str}
    """
    path = Path(file_path)
    if not path.exists():
        return {"success": False, "message": f"File not found: {file_path}", "old_content": "", "new_content": ""}

    content = path.read_text(encoding="utf-8")
    old_content = content
    lines = content.splitlines()

    if operation == "replace":
        if not search_text:
            return {"success": False, "message": "search_text required for replace", "old_content": old_content, "new_content": old_content}
        if search_text not in content:
            return {"success": False, "message": f"Search text not found in file", "old_content": old_content, "new_content": old_content}
        content = content.replace(search_text, new_text)

    elif operation == "insert_before":
        if search_text:
            if search_text not in content:
                return {"success": False, "message": "Search text not found", "old_content": old_content, "new_content": old_content}
            content = content.replace(search_text, f"{new_text}\n{search_text}")
        elif line_number is not None and 1 <= line_number <= len(lines):
            lines.insert(line_number - 1, new_text)
            content = "\n".join(lines)
        else:
            return {"success": False, "message": "search_text or valid line_number required", "old_content": old_content, "new_content": old_content}

    elif operation == "insert_after":
        if search_text:
            if search_text not in content:
                return {"success": False, "message": "Search text not found", "old_content": old_content, "new_content": old_content}
            content = content.replace(search_text, f"{search_text}\n{new_text}")
        elif line_number is not None and 1 <= line_number <= len(lines):
            lines.insert(line_number, new_text)
            content = "\n".join(lines)
        else:
            return {"success": False, "message": "search_text or valid line_number required", "old_content": old_content, "new_content": old_content}

    elif operation == "append":
        content = content + "\n" + new_text

    elif operation == "prepend":
        content = new_text + "\n" + content

    else:
        return {"success": False, "message": f"Unknown operation: {operation}", "old_content": old_content, "new_content": old_content}

    path.write_text(content, encoding="utf-8")
    return {"success": True, "message": f"Edit '{operation}' applied successfully", "old_content": old_content, "new_content": content}


def get_structure(file_path: str) -> Dict[str, Any]:
    """Extract structure from a LaTeX file."""
    path = Path(file_path)
    if not path.exists():
        return {"error": f"File not found: {file_path}"}

    content = path.read_text(encoding="utf-8")
    structure = {}

    doc_class = re.search(r'\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}', content)
    if doc_class:
        structure["document_class"] = doc_class.group(1)

    title = re.search(r'\\title\{([^}]+)\}', content)
    if title:
        structure["title"] = title.group(1)

    author = re.search(r'\\author\{([^}]+)\}', content)
    if author:
        structure["author"] = author.group(1)

    sections = []
    for pattern, level in [
        (r'\\section\{([^}]+)\}', "section"),
        (r'\\subsection\{([^}]+)\}', "subsection"),
        (r'\\subsubsection\{([^}]+)\}', "subsubsection"),
    ]:
        for m in re.finditer(pattern, content):
            sections.append({"level": level, "title": m.group(1)})
    structure["sections"] = sections

    packages = re.findall(r'\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}', content)
    structure["packages"] = list(set(packages))

    return structure


def validate_latex(file_path: str) -> List[str]:
    """Basic LaTeX syntax validation. Returns list of issues."""
    path = Path(file_path)
    if not path.exists():
        return [f"File not found: {file_path}"]

    content = path.read_text(encoding="utf-8")
    issues = []

    if "\\documentclass" not in content:
        issues.append("Missing \\documentclass declaration")
    if "\\begin{document}" not in content:
        issues.append("Missing \\begin{document}")
    if "\\end{document}" not in content:
        issues.append("Missing \\end{document}")

    open_braces = content.count("{")
    close_braces = content.count("}")
    if open_braces != close_braces:
        issues.append(f"Unbalanced braces: {open_braces} opening, {close_braces} closing")

    begin_envs = re.findall(r'\\begin\{([^}]+)\}', content)
    end_envs = re.findall(r'\\end\{([^}]+)\}', content)
    for env in set(begin_envs):
        if begin_envs.count(env) != end_envs.count(env):
            issues.append(f"Unmatched environment: \\begin{{{env}}}")

    return issues
