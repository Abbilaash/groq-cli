# Groq CLI Agent

A full-featured CLI developer assistant for Groq, written in Python. It provides an agentic reasoning loop that can read and write files, locate files, search inside files, and execute shell commands inside your workspace—all directly from your terminal. Inspired by **Claude Code**, it features rich styling, inline confirmation prompts for safety, persistent shell history, autocompletion, and slash commands.

---
<img width="1082" height="496" alt="image" src="https://github.com/user-attachments/assets/e97446ba-5541-44ef-95fe-96b6962e8a61" />


## Features

- **Interactive Shell**: A beautiful command prompt showing your workspace name, featuring input history navigation, auto-suggestions, and command completion.
- **Agentic reasoning loop**: Streams explanations dynamically and invokes tools in multiple recursive turns.
- **Full Tool Suite**:
  - `list_directory`: Navigate directory structures, filtering out build directories, virtual environments, and node modules automatically.
  - `find_files`: Locate files matching glob patterns.
  - `view_file`: Retrieve exact file lines with line numbering.
  - `write_file`: Create or overwrite files.
  - `modify_file`: Apply localized block-based search-and-replace changes safely.
  - `grep_search`: Query strings recursively inside non-ignored files.
  - `execute_command`: Run tests, compile projects, or install dependencies.
- **Safety Prompts**: Before executing dangerous operations (writing files, modifying files, running shell commands), the CLI prompts you for confirmation. You can bypass this with `--auto-approve` (`-y`) or `/config auto_approve=true`.
- **Slash Commands**:
  - `/help`: Print command manual.
  - `/exit` / `/quit`: Exit the session.
  - `/clear`: Clear terminal history/screen.
  - `/reset`: Clear the agent's memory of the conversation.
  - `/model [name]`: Fetch and open the interactive dropdown selection dialog (using arrow keys and space/enter) to select from available Groq API models, or switch directly to `[name]`.
  - `/config [key=value]`: Inspect settings or configure options (like `api_key` or `auto_approve`).

---

## Installation & Setup

Ensure you have Python 3.8+ installed on your computer.

### 1. Install Dependencies
You can install the tool in editable mode so it's globally runnable:
```bash
pip install -e .
```
This will install `groq`, `rich`, `prompt-toolkit` and configure the global command `groq-cli` pointing to the script.

### 2. Configure Groq API Key
The tool will automatically detect your `GROQ_API_KEY` environment variable.
Alternatively, when you run `groq-cli` for the first time without the environment variable, it will prompt you to input the key and save it securely in `~/.groq_cli/config.json`.

---

## Usage

### Interactive Mode
Launch the interactive shell:
```bash
groq-cli
```
You'll see a styled prompt:
```text
groq-cli (groq-cli) ❯ 
```
Ask questions or request modifications:
```text
groq-cli (groq-cli) ❯ Create a simple python script called hello.py that says hello to world
```

### Non-Interactive Mode
To run a single prompt query directly from your standard terminal shell:
```bash
groq-cli "Fix the syntax error in sample.py"
```

### Options & Flags
- `-m`, `--model [name]`: Run with a specific model (e.g., `llama3-70b-8192`).
- `-y`, `--auto-approve`: Run without interactive confirmations for dangerous tools.
- `-v`, `--version`: Output tool version details.

---

## Safety Constraints
To ensure your computer stays secure:
- Read-only tools execute automatically.
- Dangerous tools (writing files, modifications, shell command runs) prompt you for approval.
- Shell commands have a strict 60-second execution timeout.
