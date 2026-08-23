# RepoPilot 🚀

> **A Governed AI Agent for GitHub Issue Diagnosis, Sandboxed Unit Testing, and Human-Supervised Pull Requests.**  
> Built with **LangGraph** (cyclic agent orchestration) and the **Model Context Protocol (MCP)** (isolated tool integration).

---

## 1. Project Title & Overview
**RepoPilot** is an agentic software engineering system that bridges the gap between issue triage, automated debugging, and human governance. Given a GitHub issue, RepoPilot inspects repository code through an MCP server layer, formulates a root-cause diagnosis, synthesizes a targeted unified diff patch, verifies the fix against local pytest suites in an isolated sandbox, and—**only upon explicit human approval**—creates a Git feature branch, commits verified changes, and opens a structured Pull Request.

---

## 2. One-Line Description
A safe, human-governed AI agent that investigates GitHub issues, iterates on unit tests in an isolated sandbox via MCP, and opens Pull Requests only after explicit human approval.

---

## 3. Problem Statement
Modern software teams spend countless hours reproducing reported bugs, navigating unfamiliar codebases, and iterating on unit tests. Existing LLM coding tools exhibit three fundamental flaws:
1. **Linear / Stateless Generation**: Chat interfaces lack execution feedback loops. If an LLM generates a syntax error or broken import, it cannot self-correct.
2. **Brittle Tool Coupling**: Hardcoding arbitrary shell scripts or direct filesystem modifications introduces severe security risks and makes containerization difficult.
3. **Absence of Governance**: Fully autonomous write agents risk pushing regressions or force-pushing to production branches without human oversight.

RepoPilot solves this by combining **LangGraph's cyclic state graphs** with **MCP's sandboxed tool protocol** and strict **Human-in-the-Loop checkpoints**.

---

## 4. Key Features
- 🔍 **Read-Only Codebase Exploration**: Inspects repositories and searches keywords exclusively through a sandboxed Filesystem MCP server.
- 🧪 **Isolated Sandbox Execution**: Clones repositories into disposable working copies before applying patches or running tests—the original repository remains untouched.
- 🔁 **Cyclic Debugging Loop**: If a test fails, error stack traces feed into a Debug Analyzer to generate refined patches (up to a configurable `max_retries` ceiling).
- 🛑 **Strict Human Review Gate**: Pauses execution after test validation. Rejection immediately halts all Git operations; no PR is created without explicit approval.
- 🛡️ **Branch & PR Protection**: Enforces pre-commit diff validation, conventional commit formatting, and strictly prohibits pushes to default/protected branches (`main`, `master`).
- 🔌 **Unified Multi-MCP Client**: Seamlessly coordinates custom local MCP servers (Filesystem) with official ecosystem MCP servers (GitHub).
- 🤖 **24/7 Background Daemon**: Constantly monitors all repositories and automatically resolves newly opened issues end-to-end.

---

## 5. System Architecture Diagram

```
User / REST API / GitHub Webhooks
       ↓
    FastAPI
       ↓
   LangGraph (14-Node StateGraph)
       ↓
   MCP Client
   ├── Filesystem MCP (Custom In-House Server)
   │        ↓
   │   Isolated Local Sandbox (Windows Temp)
   │
   └── GitHub MCP (Prebuilt Official Server)
            ↓
       GitHub API (Issues & Pull Requests)
```

---

## 6. LangGraph StateGraph Workflow

```mermaid
flowchart TD
    START([START]) --> IA[issue_analyzer\nGitHub MCP: get_issue]
    IA --> RE[repo_explorer\nFilesystem MCP: search & read]
    RE --> CA[code_analyzer\nDiagnose Root Cause]
    
    subgraph Sandbox_Loop [Isolated Sandbox & Cyclic Debug Loop]
        CA --> PG[patch_generator\nProduce Unified Diff]
        PG --> PA[patch_applier\nApply Patch to Sandbox]
        PA --> TR[test_runner\nControlled Pytest Execution]
        TR --> V{validator\nEvaluate Test Results}
        
        V -->|FAIL & Retries < Max| DA[debug_analyzer\nAnalyze Traceback]
        DA -->|Retry Loop| PG
    end

    V -->|FAIL & Retries >= Max| FAIL([Stop / Validation Failed])
    V -->|PASS| HA{human_approval\nGatekeeper Checkpoint}
    
    HA -->|REJECT| REJ([Workflow Halted\nZero Git Changes])
    
    subgraph GitHub_Write_Pipeline [Post-Approval GitHub Pipeline]
        HA -->|APPROVE| GBC[git_branch_creator\nrepopilot/fix-...]
        GBC --> GCA[git_change_applier\nStage Verified Files]
        GCA --> GDV[git_diff_validator\nPre-Commit Diff Guard]
        GDV --> GC[git_commit\nConventional Commit]
        GC --> GP[git_push\nPush Branch to Origin]
        GP --> PRC[pr_creator\nGitHub MCP: create_pull_request]
    end

    PRC --> END_NODE([END: Pull Request Opened])
```

---

## 7. MCP (Model Context Protocol) Architecture
RepoPilot adopts the **Model Context Protocol** (developed by Anthropic) as its universal tool plane. Instead of embedding custom bash commands or raw SDK calls inside agent nodes, all tool operations are exposed as standardized JSON-RPC endpoints over `stdio` transport.

### Filesystem MCP Server (`repopilot-filesystem`)
Custom in-house MCP server enforcing strict directory boundary isolation:
- `list_files(subpath, max_depth, include_hidden)`
- `read_file(file_path, start, end)`
- `search_files(pattern, path, case_sensitive)`

### GitHub MCP Server (`@modelcontextprotocol/server-github`)
Official reference server executing read and write actions via personal access token authentication:
- Read: `get_issue`, `list_issues`, `search_repositories`, `get_file_contents`
- Write: `create_pull_request` (used exclusively after human approval)

---

## 8. Multi-Provider LLM Abstraction
RepoPilot abstracts LLM generation through LangChain's unified chat model interfaces:
- **Google Gemini**: `gemini-3.6-flash`, `gemini-2.5-pro`
- **OpenAI**: `gpt-4o`, `gpt-4o-mini`
- **Anthropic**: `claude-3-5-sonnet`
- **Local Ollama**: `llama3.2`, `deepseek-r1`

---

## 9. Installation & Setup

### Prerequisites
- Python 3.10+
- Node.js & npm (for prebuilt GitHub MCP server)
- Git

### 1. Clone & Setup Virtual Environment
```bash
git clone https://github.com/TECHYpranav07/repopilot.git
cd repopilot
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # On Linux/macOS: source .venv/bin/activate
pip install -e .
pip install pytest pytest-asyncio httpx
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and add your API keys:
```env
LLM_PROVIDER=google
LLM_MODEL=gemini-3.6-flash
GOOGLE_API_KEY=your_gemini_api_key_here
GITHUB_PERSONAL_ACCESS_TOKEN=ghp_your_github_pat_here
```

---

## 10. Usage Modes

### Mode 1: Universal CLI Runner (`run.py`)
Run on any GitHub issue interactively or via flags:
```bash
# Interactive mode (prompts for repo and issue number)
python run.py

# Direct command-line execution
python run.py --repo TECHYpranav07/ecommerce-cart-service --issue 1
```

### Mode 2: Interactive Step-by-Step Visualizer
Step through each of the 8 LangGraph stages manually:
```bash
python interactive_step_by_step.py
```

### Mode 3: Autonomous 24/7 Background Daemon (`daemon.py`)
Continuously monitors all your GitHub repositories and fixes incoming issues automatically:
```bash
python daemon.py
```

### Mode 4: FastAPI REST API
Start the server:
```bash
python -m uvicorn repopilot.api.app:app --host 0.0.0.0 --port 8000 --reload
```
Trigger investigation via REST:
```bash
curl -X POST http://localhost:8000/api/v1/investigate \
  -H "Content-Type: application/json" \
  -d '{
    "repository": "TECHYpranav07/ecommerce-cart-service",
    "issue_number": 1
  }'
```

---

## 11. Testing & Verification
RepoPilot includes a comprehensive test suite of 72 unit and end-to-end integration tests:

```bash
pytest -v
```

```
============================= 72 passed in 37.44s =============================
```

---

## 12. Security & Governance Principles
- **Sandbox Isolation**: Code edits occur exclusively in temporary directory clones.
- **Diff Guards**: Pull Requests are blocked if modifications deviate from diagnosed files.
- **Branch Protection**: Direct pushes to `main` or `master` are blocked at the code level.
- **Human Approval**: No GitHub Pull Request is created without explicit human sign-off.

---

## 13. License
MIT License. Created by [TECHYpranav07](https://github.com/TECHYpranav07).
