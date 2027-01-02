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

## Key ideas

- **MCP client:** connects to GitHub's official remote MCP server with `langchain-mcp-adapters`. Tools are discovered at run time, not hard-coded.
- **Agent for reading, direct call for writing:** the LLM chooses tools only for exploring. Writing is done by plain code with exact inputs.
- **Read-only allowlist:** the agent receives 3 read tools out of the 47 the server listed for my token. It cannot see any write tool.
- **Human approval:** nothing is written to GitHub until a person ticks a fix and clicks the button.
- **Structured output:** Gemini fills Pydantic forms (`Category`, `Fixes`, `Review`), not free text.
- **Hybrid scoring:** the LLM judges each category, and code clamps the scores, calculates the overall score and sorts the fixes.
- **Schema-checked writes:** the `issue_write` call matches the tool's published schema (`method`, `owner` and `repo` are required).

## Tech stack

LangGraph · LangChain `create_agent` · `langchain-mcp-adapters` · GitHub MCP server · Gemini 2.5 Flash · Pydantic · Streamlit
## Setup

**1. Clone and create a virtual environment**
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**2. Create a GitHub fine-grained token** (Settings → Developer settings → Personal access tokens → Fine-grained tokens)

| Setting | Value |
|---|---|
| Repository access | Only select repositories (the repos where issues may be created) |
| Contents | Read-only |
| Issues | Read and write |
| Metadata | Read-only (added automatically) |

Tokens can always read public repos, so reviewing works on any public repo. Issue creation works only on the repos you selected.

**3. Create a `.env` file**
```text
GEMINI_API_KEY=your_gemini_key
GITHUB_TOKEN=github_pat_xxxxx
```
## Usage

1. Paste a repo link, for example `https://github.com/username/repo`.
2. Click **Review this repo** and wait about a minute.
3. Read the scores and the fix list.
4. Tick the fixes you want, then click **Create selected issues**.
5. Open the repo's **Issues** tab to see them.





**4. Run**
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

- Evaluate the scores against manually rated repos and report the error
- Add a custom MCP server with job-market data, to compare a repo's tech stack with what employers ask for
- Add a downloadable review report
- Detect duplicate issues before creating new ones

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
