# 🔍 GitHub Repo Reviewer

A LangGraph agent that reads any public GitHub repo through the **GitHub MCP server**, scores it for internship readiness, proposes fixes, and creates GitHub issues for the fixes **you approve**.

![Agent workflow](graph.png)

## What it does

1. You paste a GitHub repo link.
2. An agent explores the repo using read-only MCP tools (files, README, commits, issues).
3. Gemini scores the repo in 6 categories, and code calculates the overall score.
4. You see a prioritized fix list with concrete steps.
5. You tick the fixes you want. Only then does the app create GitHub issues, one per fix.
