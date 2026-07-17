# Production-Grade OpenAI Agents SDK Framework

This is a complete, production-ready, enterprise-grade AI Agent Framework built from scratch using the official **OpenAI Agents SDK**. 

It implements clean architecture principles, asynchronous workflows, structured logging, safe Model Context Protocol (MCP) integrations, human-in-the-loop (HITL) approval workflows, and SQL conversation state persistence.

---

## 🏗️ Architecture & Directory Structure

The framework is decoupled into modular layers to maintain high testability and adhere to SOLID principles:

```
d:\Agent AI/
├── requirements.txt         # Package dependencies (openai-agents, pydantic-settings, etc.)
├── .env.example             # Configuration settings template
├── README.md                # System documentation and execution guide
├── config.py                # Configuration management and Pydantic validation
├── main.py                  # CLI Interface, bootstrap entry point, and execution loop
├── agent/
│   ├── __init__.py          # Exports for agent orchestrations
│   ├── core.py              # Specialized agents (Orchestrator, FilesystemAgent, WeatherAgent)
│   └── handoffs.py          # Post-init directed graph handoff routes (prevents circular imports)
├── tools/
│   ├── __init__.py          # Reusable tool exports
│   ├── base.py              # Custom @framework_tool wrapper injecting HITL default parameters
│   └── filesystem.py        # Safe filesystem CRUD tools with path traversal protection
├── mcp_integration/
│   ├── __init__.py          # MCP connection exports
│   └── manager.py           # Stdio/SSE connection managers wrapping MCPServerManager
├── streaming/
│   ├── __init__.py          # Streaming utility exports
│   └── process.py           # Decoupled async stream parser and console CLI printer
├── state/
│   ├── __init__.py          # Session backend exports
│   └── memory.py            # InMemorySession, SqliteSession, and SessionManager factories
├── hitl/
│   ├── __init__.py          # HITL utility exports
│   └── approval.py          # Dynamic approval deciders and thread-safe CLI approval loop
└── utils/
    ├── __init__.py          # Utility helpers
    └── logging.py           # JSON and Colorized Console structured log handlers
```

---

## 🌟 Key Features

1. **Multi-Agent Orchestration & Handoffs**: Automatically delegates tasks to specialized sub-agents (`Orchestrator`, `FilesystemAgent`, `WeatherAgent`) using the SDK's native `handoff` tools.
2. **Human-In-The-Loop (HITL) Approvals**: Automatically pauses execution when sensitive tools (e.g. deleting files) are triggered, asking the user for confirmation (`y/n/abort`) via command line, and resumes execution seamlessly using modified run states.
3. **Structured Logging**: Exposes colorized output for local terminal execution and structured single-line JSON formatters for production log aggregators.
4. **Decoupled Asynchronous Streaming**: Streams output tokens, reasoning tokens, tool lifecycle logs, and agent updates. The parsing logic is independent of the CLI output layer, allowing easy adaptation to WebSockets or FastAPI APIs.
5. **Model Context Protocol (MCP)**: Automatically spins up, connects, and cleans up local stdio-based servers (like Filesystem and Weather) and remote SSE-based servers using NPM/Node command executors.
6. **Robust SQLite Session Memory**: Persists full conversational history (including raw tool executions, agent handoffs, and LLM text segments) in a local SQL database. It dynamically encodes and decodes the SDK's 30+ conversation types using Python's runtime reflection.

---

## 🚀 Setup & Installation

### 1. Prerequisite Packages
Verify that **Python 3.12+** and **Node.js** (for MCP servers) are installed on your machine.

### 2. Prepare the Virtual Environment
If you haven't activated your virtual environment:
```bash
# Windows PowerShell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
Install the required packages in your active environment:
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy the configuration template to a local `.env` file:
```bash
cp .env.example .env
```
Open the `.env` file and insert your API credentials:
```env
OPENAI_API_KEY=your_actual_key_here
```

---

## 💬 Execution Commands

### 1. Start Interactive Chat (REPL Mode)
Run the framework in interactive chat mode. This initializes the multi-agent system and starts the console loop:
```bash
python main.py
```

### 2. Run in SQLite Persistent Session Mode
To persist conversation state across server restarts, enable the SQLite backend. You can specify a custom `session-id` to resume previous chats:
```bash
python main.py --session-backend sqlite --session-id user-session-123
```

### 3. Run a Single Prompt (Batch Mode)
Execute a single query directly and exit:
```bash
python main.py "List the files inside the current directory"
```
```bash
python main.py "What is the weather in Paris?"
```

### 4. Trigger Human-In-The-Loop Approval (Demo)
Ask the agent to write a file, then ask it to delete the file. The framework will detect the sensitive deletion tool, pause the agent, print the arguments, and ask you to confirm:
```
User > create a file named secrets.txt with text '1234'
[Tool Call] Calling write_file with args: {'content': '1234', 'file_path': 'secrets.txt'}
[Tool Output] write_file -> Successfully wrote to file 'secrets.txt'.

User > now delete secrets.txt
============================================================
⚠️  HUMAN-IN-THE-LOOP APPROVAL REQUIRED
============================================================
The agent has requested execution of 1 sensitive tool(s):

[1] Tool: delete_file
    Arguments: {'file_path': 'secrets.txt'}
------------------------------------------------------------
Action: Approve execution? [y]es / [n]o / [a]bort: y
Status: Approved tool 'delete_file'
============================================================
[Tool Output] delete_file -> Successfully deleted file 'secrets.txt'.
```

---

## 🔒 Security & Path Validation Guardrails

To prevent malicious path traversal exploits, all file operations validate that target files or folders reside inside allowed path roots (configured via `MCP_FILESYSTEM_ALLOWED_ROOTS` in `.env`). 

Attempting to run a file command targeting a folder outside the authorized boundaries throws an immediate `PermissionError`:
```python
# Blocked Traversal Attack
validate_safe_path('../../Windows/System32/cmd.exe')
# Raises: PermissionError: Access Denied: Path '../../Windows/System32/cmd.exe' lies outside allowed root directories.
```
