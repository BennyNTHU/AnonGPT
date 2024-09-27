import os
from langchain_openai import OpenAIEmbeddings, ChatOpenAI

CHUNK_SIZE = 100
CHUNK_OVERLAP = 10
DEBUG = False
LANGFUSE = False # Use Langfuse or LangSmith to trace
LLM = "gpt-4o-mini"  # or any other key from the dictionary
TEMPERATURE = 0.5
EMBEDDING_MODEL = "text-embedding-3-small"
MAX_OUTPUT_TOKEN_LIMIT = 500

# 環境變數


os.environ['OPENAI_API_KEY'] = "your-api-key"
os.environ['GOOGLE_JSON_API'] = "your-api-key"
os.environ['GOOGLE_SEARCH_ENGINE_ID'] = "your-api-key"
os.environ['LANGFUSE_PUBLIC_KEY'] = "your-api-key"
os.environ['LANGFUSE_SECRET_KEY'] = "your-api-key"
os.environ['LANGCHAIN_API_KEY'] = "your-api-key"

if LANGFUSE:
    os.environ["LANGFUSE_HOST"] = "https://cloud.langfuse.com"
    os.environ['LANGCHAIN_TRACING_V2'] = "false"
else:
    os.environ['LANGCHAIN_TRACING_V2'] = "true"

# path

working_dir = "./agent/processing/"
if not os.path.exists(working_dir):
    os.makedirs(working_dir)

output_dir = "./agent/agent_output/"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

user_upload = "./agent/user_upload/"
if not os.path.exists(user_upload):
    os.makedirs(user_upload)

database_path = "./agent/database/"
if not os.path.exists(database_path):
    os.makedirs(database_path)

# Dictionary mapping model names to LLM instances
llm_mapping = {
    "babbage-002": ChatOpenAI(model="babbage-002", temperature=TEMPERATURE, cache=True),
    "davinci-002": ChatOpenAI(model='davinci-002', temperature=TEMPERATURE, cache=True),
    "gpt-3.5-turbo": ChatOpenAI(model='gpt-3.5-turbo', temperature=TEMPERATURE, cache=True),
    "gpt-3.5-turbo-16k": ChatOpenAI(model='gpt-3.5-turbo-16k', temperature=TEMPERATURE, cache=True),
    "gpt-3.5-turbo-instruct": ChatOpenAI(model='gpt-3.5-turbo-instruct', temperature=TEMPERATURE, cache=True),
    "gpt-4": ChatOpenAI(model='gpt-4o-mini', temperature=TEMPERATURE, cache=True),
    "gpt-4-turbo": ChatOpenAI(model='gpt-4-turbo', temperature=TEMPERATURE, cache=True),
    "gpt-4o-mini": ChatOpenAI(model='gpt-4o-mini', temperature=TEMPERATURE, cache=True),
    "gpt-4o": ChatOpenAI(model='gpt-4o', temperature=TEMPERATURE, cache=True),
}

embedding_mapping = {
    "text-embedding-3-small": OpenAIEmbeddings(model="text-embedding-3-small", api_key=os.environ['OPENAI_API_KEY']),
    "text-embedding-3-large": OpenAIEmbeddings(model="text-embedding-3-large", api_key=os.environ['OPENAI_API_KEY']),
}

# Build model

anon_base_model = llm_mapping[LLM]
openai_embeddings = embedding_mapping[EMBEDDING_MODEL]
