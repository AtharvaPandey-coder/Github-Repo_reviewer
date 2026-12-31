import os, json, asyncio
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()

async def main():
    client = MultiServerMCPClient({
        "github": {
            "url": "https://api.githubcopilot.com/mcp/",
            "transport": "streamable_http",
            "headers": {"Authorization": f"Bearer {os.getenv('GITHUB_TOKEN')}"},
        }
    })
    tools = await client.get_tools()
    tool = next(t for t in tools if t.name == "issue_write")
    schema = tool.args_schema if isinstance(tool.args_schema, dict) else tool.args_schema.model_json_schema()
    print("REQUIRED:", schema.get("required"))
    print("ALL KEYS:", list(schema.get("properties", {}).keys()))
    print(json.dumps(schema, indent=2)[:3000])

asyncio.run(main())