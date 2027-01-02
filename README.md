# 🔍 GitHub Repo Reviewer

A LangGraph agent that reads any public GitHub repo through the **GitHub MCP server**, scores it for internship readiness, proposes fixes, and creates GitHub issues for the fixes **you approve**.

![Agent workflow](graph.png)

## What it does

1. You paste a GitHub repo link.
2. An agent explores the repo using read-only MCP tools (files, README, commits, issues).
3. Gemini scores the repo in 6 categories, and code calculates the overall score.
4. You see a prioritized fix list with concrete steps.
5. You tick the fixes you want. Only then does the app create GitHub issues, one per fix.


## How it works

```text
START → gather_facts → scores_repo → approve_fixes (PAUSE) → router
                                                               ├─ something ticked → create_issues → END
                                                               └─ nothing ticked  → END
```

| Node | Type | Job |
|---|---|---|
| `gather_facts` | Agent + MCP read tools | Explores the repo and collects facts |
| `scores_repo` | LLM judge + code | Scores 6 categories; code averages and sorts |
| `approve_fixes` | Human-in-the-loop | `interrupt()` pauses the graph until you choose |
| `router_function` | Code | Stops if nothing was approved |
| `create_issues` | Direct MCP call | Creates one issue per approved fix |

### The 6 scoring categories

1. README quality
2. Project structure
3. Setup instructions
4. Commit history
5. Demo and results
6. Tests and license


## Key ideas

- **MCP client.** The app connects to GitHub's official remote MCP server with `langchain-mcp-adapters`. Tools are discovered at run time with `get_tools()` and are not hard-coded.
- **Agent for reading, direct call for writing.** The LLM chooses tools only while exploring. Writing is done by plain code with exact inputs.
- **Read-only allowlist.** The agent receives 3 tools (`get_file_contents`, `list_commits`, `list_issues`). The server listed 47 tools for my token when I checked, including tools that edit or delete files. None of those reach the agent.
- **Human approval.** Nothing is written to GitHub until a person ticks a fix and clicks the button. The graph is paused with `interrupt()` and continues with `Command(resume=...)`.
- **Structured output.** Gemini fills Pydantic forms (`Category`, `Fixes`, `Review`) and never returns free text for the scores.
- **Hybrid scoring.** The LLM judges each category. Code clamps the scores, calculates the overall score and sorts the fixes.
- **Schema-checked writes.** The `issue_write` call matches the tool's published schema: `method`, `owner` and `repo` are required, and `method="create"` creates a new issue.
- **Streamlit session state.** The review, the thread ID and the current stage are kept in `st.session_state`, and the graph is cached, so the paused run survives Streamlit's reruns.

## Tech stack

LangGraph · LangChain `create_agent` · `langchain-mcp-adapters` · GitHub MCP server · Gemini 2.5 Flash · Pydantic · Streamlit
## Setup

**1. Clone the repo and create a virtual environment** (Python 3.11 or newer)

```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**2. Create a GitHub fine-grained token**

GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token

| Setting | Value |
|---|---|
| Repository access | Only select repositories (the repos where issues may be created) |
| Contents | Read-only |
| Issues | Read and write |
| Metadata | Read-only (added automatically) |

Fine-grained tokens can always read public repos, so reviewing works on any public repo. Issue creation works only on the repos you selected.

**3. Create a `.env` file in the project folder**

```text
GEMINI_API_KEY=your_gemini_key
GITHUB_TOKEN=github_pat_xxxxx
```

**4. Run the app**

```bash
streamlit run app.py
```

## Safety notes

- The agent reads text written by other people (READMEs, issues), which could contain instructions meant to mislead an LLM. The agent has read-only tools, and every write needs human approval.
- Keep `.env` out of Git. Use a token limited to the repos you need, with a short expiry.
- Use issue creation only on repos you own.

## Known limitations

- The scores come from an LLM reading a text summary of the repo. They are an estimate, not a measurement.
- The agent samples key files and does not read every file in large repos.
- The points gained per fix (`gain`) are an estimate.
- Clicking **Create selected issues** twice creates duplicate issues.
- The paused run is kept in memory, so closing the app discards it.

## Future improvements

- Measure the scores against manually rated repos and report the error
- Add a custom MCP server with job-market data, to compare a repo's tech stack with what employers ask for
- Detect duplicate issues before creating new ones
- Add a downloadable review report

## Project structure

```text
├── app.py              # agent and Streamlit UI
├── requirements.txt
├── .env                # secrets (not committed)
├── .gitignore
└── README.md
```
## Author

**Atharva Pandey**, B.Tech Computer Science student building toward an AI/ML engineering career.
