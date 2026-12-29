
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








