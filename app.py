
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
load_dotenv()

GEMINI_API_KEY=os.getenv('GEMINI_API_KEY')
READ_FILES_CONTENT={'get_file_contents','list_commits','list_issues'}
GITHUB_TOKEN=os.getenv('GITHUB_TOKEN')


## fix 
# a fresh model each time avoids "event loop closed" errors in Streamlit
def make_llm():
    return ChatGoogleGenerativeAI(model='gemini-2.5-flash',google_api_key=os.getenv('GEMINI_API_KEY'))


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
    actions:list[str]=Field(description='2 to 4 conmcrete steps . That the user should take')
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
    selected:list # fixes that are selected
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
    tools=await github_client().get_tools()
    read_tools=[t for t in tools if t.name in READ_FILES_CONTENT]

    if  not read_tools:
        raise RuntimeError(f"no read tools found .. ONly tools are {[t.name for t in tools]}")# t.name prints readable names and not whole tool objects.

    agent=create_agent(model=make_llm(),tools=read_tools)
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
    return {'notes':result['messages'][-1].text[:12000]}

def scores_repo(state:State):
    prompt = f"""You are a strict reviewer who checks if a student's GitHub repo is internship-ready.

FACTS about the repo:
{state['notes']}

Score EXACTLY these 6 categories from 0 to 10, using only the facts above:
1. README quality (clear description, features, tech stack)
2. Project structure (sensible files, .gitignore, no junk files)
3. Setup instructions (a stranger can install and run it)
4. Commit history (regular, meaningful messages)
5. Demo and results (screenshots, results, a live link)
6. Tests and license

Then write 3 to 6 fixes. For each fix, list concrete steps in actions and estimate the gain."""

    result=make_llm().with_structured_output(Review).invoke(prompt)
    data=result.model_dump()

    for c in data['categories']:
        c['score']=max(0,min(10,c['score']))
    scores=[c['score'] for c in data['categories']]
    data['overall']=round(sum(scores)/len(scores),1) if scores else 0
    for f in data['fix']:
        f['gain']=max(1,min(3,f['gain']))
    data['fix'].sort(key=lambda f: (f['priority'],-f['gain']))
    return {'review':data}



def approve_fixes(state:State):
    response=interrupt({
        'question':'which fixes do you want me to apply to your repository',
        'fixes':state['review']
    })

    return {'selected':response}

def router_function(state:State):
    return 'issues' if state['selected'] else 'stop'


async def create_issues(state:State):
    tool_name={t.name: t for t in  await github_client().get_tools()}
    tool = tool_name.get('issue_write')


#list(tool) crashed when tool was None. tool_name is the dictionary of all tools, so list(tool_name) gives their names.
    if tool is None:
        return{"result":f"NO create-issue tools found.Only listed tools are {list(tool_name)}"}

    lines=[]

    for i in state['selected']:
        fix=state['review']['fix'][i]
        args={
            'owner':state['owner'],
            'repo':state['repo'],
            'title':fix['title'],
            'body':issue_body(fix),
            'method':'create'
        }

        try:
            await tool.ainvoke(args)
            lines.append(f"Created Issue : {fix['title']}")
        except Exception as e:
            lines.append(f"Failed :{fix['title']} as {e}")

    return {'final':"\n".join(lines)}



### cached because the graph then survives reruns and pauses ####
@st.cache_resource
def build_graph():
    g=StateGraph(State)
    g.add_node('gather_facts',gather_facts)
    g.add_node('scores_repo',scores_repo)
    g.add_node('approve_fixes',approve_fixes)
    g.add_node('create_issue',create_issues)

    g.add_edge(START,'gather_facts')
    g.add_edge('gather_facts','scores_repo')
    g.add_edge('scores_repo','approve_fixes')
    g.add_conditional_edges(
        'approve_fixes',router_function,
        {'issue':'create_issue','stop':END}
    )
    g.add_edge('create_issue',END)

    return g.compile(checkpointer=InMemorySaver())



#################### Streamlit ##################################

st.set_page_config(page_title="Github Repo Reviewer")
st.title("Github Repo Reviewer")
st.write("Paste a GitHub repo link. The agent reads it through the GitHub MCP server and scores it for internship readiness.")

if not GEMINI_API_KEY or not GITHUB_TOKEN:
    st.error('Add GEMINI_API_KEY and GITHUB_TOKEN to your .env file.')
    st.stop()


app=build_graph()

if 'stage' not in st.session_state:
    st.session_state.stage='idle'  # idle -> waiting -> done


repo_url = st.text_input('GitHub repo URL', placeholder='https://github.com/username/repo')

if st.button("Review this Repo"):
    parsed =parse_repo(repo_url)

    if parsed is None:
        st.error("Please paste a valid GitHub repo link.")
    else:
        owner,repo=parsed
        for k  in st.session_state.keys():
            if k.startswith('fix_'):
                del st.session_state[k]

        st.session_state.thread_id=str(uuid.uuid4())
        config={'configurable':{'thread_id':st.session_state.thread_id}}
        start={'owner':owner,'repo':repo,'notes':'','review':None,'selected':[],'final':''}
        try:
            with st.spinner("Agent is running ...PLease Wait"):
                out=asyncio.run(app.ainvoke(start,config))
            if '__interrupt__' not in out:
                raise RuntimeError('The graph did not pause for approval.')
            st.session_state.review=out['__interrupt__'][0].value['review']
            st.session_state.stage='waiting'
        except Exception as e:
            st.session_state.stage='idle'
            st.error(f"Something went wrong :{e}")

if st.session_state.stage in ('waiting','done'):
    review=st.session_state.review

    st.subheader("Score")
    st.metric('Internship readlines',f"{review['overall']} / 10")

    for c in review['categories']:
        st.write(f"**{c['name']}  Score ->{c['score']}/10**   and the reason is {c['reason']}")

    if st.session_state.stage == 'waiting':
        st.subheader("Fixes (most important first)")
        st.write('Tick the fixes you want created as GitHub issues on this repo.')

        for i ,fix in enumerate(review['fix']):
            st.checkbox(f"P{fix['priority']}: {fix['title']} (+{fix['gain']} points)",key=f"fix_{i}")
            st.markdown(f"{a} - " for a in fix['actions'])

        if st.button('Create Selected Issue'):
            chosen=[i for i in range(len(review['fix'])) if st.session_state.get(f'fix_{i}')]
            if not chosen:
                st.warning('Tick at least one fix first.')
            else:
                config={'configurable':{'thread_id':st.session_state.thread_id}}
                with st.spinner('Creating issues...'):
                    out=asyncio.run(app.ainvoke(Command(resume=chosen),config))
                st.session_state.outcome=out.get('final','')
                st.session_state.stage='done'
                st.rerun()

    else:
        st.subheader('Result')
        st.text(st.session_state.outcome or 'No issues were created.')



        














