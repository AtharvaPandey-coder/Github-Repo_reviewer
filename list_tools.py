import os
import asyncio
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()


def get_schema(tool):
    """Return the tool's schema as a dictionary."""
    if isinstance(tool.args_schema, dict):
        return tool.args_schema
    return tool.args_schema.model_json_schema()


async def main():
    client = MultiServerMCPClient({
        "github": {
            "url": "https://api.githubcopilot.com/mcp/",
            "transport": "streamable_http",
            "headers": {"Authorization": f"Bearer {os.getenv('GITHUB_TOKEN')}"},
        }
    })
    tools = await client.get_tools()
    tools = sorted(tools, key=lambda t: t.name)

    lines = [f"TOTAL TOOLS: {len(tools)}", ""]
    for t in tools:
        schema = get_schema(t)
        lines.append(f"NAME     : {t.name}")
        lines.append(f"WHAT     : {(t.description or '').strip()[:100]}")
        lines.append(f"REQUIRED : {schema.get('required', [])}")
        lines.append(f"ALL KEYS : {list(schema.get('properties', {}).keys())}")
        lines.append("-" * 50)

    text = "\n".join(lines)
    print(f"Found {len(tools)} tools. Names only:")
    for t in tools:
        print(" -", t.name)

    with open("tools_list.txt", "w", encoding="utf-8") as f:
        f.write(text)
    print("\nFull details saved in tools_list.txt")


asyncio.run(main())