
import os
import uuid
from urllib.parse import urlparse
import asyncio

import streamlit as st
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt,Command
from langchain.agents import create_agent
from typing import TypedDict,Any
from pydantic import BaseModel,Field
from langchain_mcp_adapters.client import MultiServerMCPClient


model=ChatGoogleGenerativeAI(model='gemini-2.5-flash',google_api_key=os.getenv('GEMINI_API_KEY'))
READ_FILES_CONTENT={'get_file_contents','list_commits','list_issues'}
GITHUB_TOKEN=os.getenv('GITHUB_TOKEN')

def make_llm():
    return model


def github_client():
    return MultiServerMCPClient(
        {
            'github':{
                'url':'https://api.githubcopilot.com/mcp/',
                'transport':'streamable_http',
                'headers':{'Authorization':f"Bearer {GITHUB_TOKEN}"}
            }
        }
    )

####### Structured Output ###########
class Category(BaseModel):
    name:str=Field(description='exact  category name from the rubric')
    score:int=Field(description='score from 0 to 10')
    reason:str=Field(description='give a one line decision like why you rate this repository,based on the facts.')


class Fixes(BaseModel):
    title:str=Field(description='short action title .. for example = Add a screenshot')
    actions:list[str]=Field(description='2 to 4 conmcrete steps . That the usert should take')
    priority:int=Field(description='1 = most important for recruiters, 3 = nice to have')
    gain: int = Field(description="Points (1 to 3) the overall score would rise if this fix is done")


class Review(BaseModel):
    categories:list[Category]
    fix:list[Fixes]


################## Initializing the state ###################
class State(TypedDict):
    owner:str # pasting the user repo full
    repo:str # They are needed because github mcp tools needs owner and repo
    notes:str # facts collected by mcp tools
    review:Any# review means what things needs to be fixed 
    selected:str # fixes that are selected
    final:str # what happened at the end

##### Helper Functions ############

def parse_repo(url):
    """Breaks the url into owner and repo so the github mcp tools we can use"""
    if "github.com" not in url:
        return None
    result=urlparse(url.strip()).path.strip('/').split('/')
    if len(result) < 2:
        return None
    return result[0],result[1].removesuffix('.git') 

def issue_body(fix):
    steps ="\n".join(f" - {a}" for a in fix['actions'])
    return f"**Steps**\n{steps}"


### Nodes ####

async def gather_facts(state:State):
    tools=await github_client().list_tools()
    read_tools=[t for t in tools if t in READ_FILES_CONTENT]

    if  not read_tools:
        raise RuntimeError(f"no read tools found .. ONly tools are {[t for t in tools]}")

    agent=create_agent(model=model,tools=read_tools)
    prompt=f"""
You are collecting FACTS about the GitHub repo owner='{state['owner']}', repo='{state['repo']}'.
Use your tools to do this:
1. List the root folder (get_file_contents with an empty path).
2. Read README.md.
3. List the 10 latest commits.
4. List the open issues.

Then reply with FACTS only, as bullet points:
- all root files and folders
- whether these exist: README.md, requirements.txt, LICENSE, .gitignore, a tests folder, screenshots or images
- the README text (first 3000 characters)
- the latest commit messages and their dates
- number of open issues
Do not give advice. Do not guess. If something is missing, write 'MISSING'.

"""
    result=await agent.ainvoke({'messages':[('user',prompt)]},{'recursion_limit':30})
    return {'notes':result['messages'][-1].text}







