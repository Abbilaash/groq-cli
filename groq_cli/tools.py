import pathlib
import subprocess
import sys
import fnmatch

# List of tools that require user confirmation before execution
DANGEROUS_TOOLS = {"write_file", "modify_file", "execute_command"}

# JSON schema definitions of tools for the Groq client library
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List contents of the current directory or a subdirectory. Automatically filters out common development directories (like .git, node_modules, venv, __pycache__).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The directory path to list. Defaults to the current directory '.'."}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_files",
            "description": "Recursively locate files matching a specific glob pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "The glob pattern to match (e.g. '*.py', '**/config.json')."},
                    "path": {"type": "string", "description": "The search root path. Defaults to '.'."}
                },
                "required": ["pattern"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "view_file",
            "description": "Read file contents, with optional line range controls. Always displays line numbers for reference.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The path to the file to view."},
                    "start_line": {"type": "integer", "description": "1-indexed starting line number. Defaults to 1."},
                    "end_line": {"type": "integer", "description": "1-indexed ending line number. Defaults to the end of the file."}
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create a new file or overwrite an existing file with complete content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The target file path."},
                    "content": {"type": "string", "description": "The full text content of the file."}
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "modify_file",
            "description": "Performs a localized search-and-replace modification inside a file. Use this instead of write_file for edits. Ensure that the 'search' block uniquely matches exactly one block in the file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The target file path."},
                    "search": {"type": "string", "description": "The exact block of text to look for in the file (include indentation and newlines)."},
                    "replace": {"type": "string", "description": "The replacement block of text."}
                },
                "required": ["path", "search", "replace"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "grep_search",
            "description": "Recursively searches all non-ignored files for occurrences of a literal query string.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The substring to search for."},
                    "path": {"type": "string", "description": "The search root path. Defaults to '.'."}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_command",
            "description": "Execute a shell command inside the workspace. Returns the exit code, stdout, and stderr. Features a 60-second timeout to prevent lock-ups.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "The terminal command to run."}
                },
                "required": ["command"]
            }
        }
    }
]

# Tool implementation functions

def list_directory(path: str = ".") -> str:
    base = pathlib.Path(path).resolve()
    if not base.exists():
        return f"Error: Path '{path}' does not exist."
    if not base.is_dir():
        return f"Error: Path '{path}' is not a directory."
        
    ignore_dirs = {'.git', 'node_modules', 'venv', '.venv', '__pycache__', '.gemini', '.pytest_cache'}
    
    lines = []
    try:
        for item in sorted(base.iterdir()):
            if item.name in ignore_dirs:
                continue
            relative = item.relative_to(base)
            suffix = "/" if item.is_dir() else ""
            lines.append(f"{relative}{suffix}")
    except Exception as e:
        return f"Error listing directory: {e}"
        
    if not lines:
        return "Directory is empty."
    return "\n".join(lines)

def find_files(pattern: str, path: str = ".") -> str:
    base = pathlib.Path(path).resolve()
    if not base.exists():
        return f"Error: Path '{path}' does not exist."
        
    ignore_dirs = {'.git', 'node_modules', 'venv', '.venv', '__pycache__', '.gemini'}
    matches = []
    
    try:
        for item in base.rglob('*'):
            # Skip ignored directories in path
            if any(part in ignore_dirs for part in item.parts):
                continue
            if item.is_file() and fnmatch.fnmatch(item.name, pattern):
                relative = item.relative_to(base)
                matches.append(str(relative))
    except Exception as e:
        return f"Error finding files: {e}"
        
    if not matches:
        return "No matching files found."
    return "\n".join(matches)

def view_file(path: str, start_line: int = 1, end_line: int = None) -> str:
    p = pathlib.Path(path).resolve()
    if not p.exists():
        return f"Error: File '{path}' does not exist."
    if not p.is_file():
        return f"Error: '{path}' is not a file."
        
    try:
        with open(p, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
    except Exception as e:
        return f"Error reading file '{path}': {e}"
        
    total_lines = len(lines)
    s = max(1, start_line)
    e = min(total_lines, end_line) if end_line is not None else total_lines
    
    if s > total_lines:
        return f"Error: start_line {start_line} is greater than total lines ({total_lines})."
    if s > e:
        return f"Error: start_line {start_line} is greater than end_line {end_line}."
        
    selected_lines = lines[s-1:e]
    formatted = []
    for idx, line in enumerate(selected_lines, s):
        formatted.append(f"{idx:4d} | {line}")
        
    header = f"--- Viewing '{path}' (Lines {s}-{e} of {total_lines}) ---\n"
    return header + "".join(formatted)

def write_file(path: str, content: str) -> str:
    p = pathlib.Path(path).resolve()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return f"Successfully wrote file '{path}'."
    except Exception as e:
        return f"Error writing file '{path}': {e}"

def modify_file(path: str, search: str, replace: str) -> str:
    p = pathlib.Path(path).resolve()
    if not p.exists():
        return f"Error: File '{path}' does not exist."
    try:
        content = p.read_text(encoding='utf-8')
    except Exception as e:
        return f"Error reading file '{path}': {e}"
        
    if search not in content:
        return f"Error: Search text block not found in '{path}'. Please provide an exact substring match."
        
    occurrences = content.count(search)
    if occurrences > 1:
        return f"Error: Search text occurs {occurrences} times in '{path}'. Provide a more specific search block."
        
    new_content = content.replace(search, replace)
    try:
        p.write_text(new_content, encoding='utf-8')
        return f"Successfully modified '{path}'."
    except Exception as e:
        return f"Error writing file '{path}': {e}"

def grep_search(query: str, path: str = ".") -> str:
    base = pathlib.Path(path).resolve()
    results = []
    
    ignore_dirs = {'.git', 'node_modules', 'venv', '.venv', '__pycache__', '.gemini', '.pytest_cache', 'dist', 'build'}
    
    try:
        for p in base.rglob('*'):
            if any(part in ignore_dirs for part in p.parts):
                continue
            if p.is_file():
                try:
                    with open(p, 'r', encoding='utf-8', errors='ignore') as f:
                        for line_num, line in enumerate(f, 1):
                            if query in line:
                                rel_path = p.relative_to(base)
                                results.append(f"{rel_path}:{line_num}: {line.strip()}")
                                if len(results) >= 50:
                                    return "\n".join(results) + "\n(Truncated after 50 matches)"
                except Exception:
                    pass
    except Exception as e:
        return f"Error searching directory: {e}"
        
    if not results:
        return "No matches found."
    return "\n".join(results)

def execute_command(command: str) -> str:
    try:
        result = subprocess.run(
            command,
            shell=True,
            text=True,
            capture_output=True,
            timeout=60,
            encoding='utf-8',
            errors='replace'
        )
        output = []
        if result.stdout:
            output.append(result.stdout)
        if result.stderr:
            output.append(result.stderr)
            
        status = f"[Exit code: {result.returncode}]"
        if not output:
            return f"{status} (No stdout/stderr output)"
        return f"{status}\n" + "".join(output)
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 60 seconds."
    except Exception as e:
        return f"Error executing command: {e}"

# Tool dispatcher

def execute_tool(name: str, arguments: dict) -> str:
    """Dispatches a tool call to its corresponding Python function."""
    if name == "list_directory":
        return list_directory(arguments.get("path", "."))
    elif name == "find_files":
        return find_files(arguments.get("pattern"), arguments.get("path", "."))
    elif name == "view_file":
        return view_file(
            arguments.get("path"),
            arguments.get("start_line", 1),
            arguments.get("end_line")
        )
    elif name == "write_file":
        return write_file(arguments.get("path"), arguments.get("content"))
    elif name == "modify_file":
        return modify_file(
            arguments.get("path"),
            arguments.get("search"),
            arguments.get("replace")
        )
    elif name == "grep_search":
        return grep_search(arguments.get("query"), arguments.get("path", "."))
    elif name == "execute_command":
        return execute_command(arguments.get("command"))
    else:
        return f"Error: Tool '{name}' is not recognized."
