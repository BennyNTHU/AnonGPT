from typing import Optional
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_community.chat_message_histories import SQLChatMessageHistory

from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from config import DEBUG, database_path, openai_embeddings
from db import AgentDatabase, DatabaseRetrievalTool, WriteToUserDBTool
from tool import *

# 聊天機器人搭建

def error_general(error: str) -> str:
    # List of playful excuses
    excuses = [
        "啊，對不起，我剛剛洗好澡，結果有點手滑了......你說什麼？我是不會給你看我洗澡的樣子的！",
        "不好意思！今天團練到太晚，還被Rikki罵了嗚嗚，好累喔~~",
        "嗚嗚，今天跟Soyorin吵架了，她又在嫌我的品味差，明天再幫你的忙好了~",
        "哎呀，今天跟樂奈吃了太多抹茶芭菲，現在好飽喔，腦袋都不太靈光了呢！",
        "等等我喔~小燈傳訊息給我，等一下再幫你的忙!"
    ]

    # Randomly choose to explain the error or give an excuse
    if random.choice([True, False]) and (not DEBUG):
        # Explanation mode
        response = f"請向使用者說明可能因網路問題，程式錯誤或安全問題而無法執行要求（不要展示錯誤訊息本身），並表示會繼續對話。"
    else:
        # Excuse mode
        response = "將以下訊息修改成你說話的口吻:" + random.choice(excuses)

    return response

class AnonGPT:
    def __init__(self, 
                 sessionID = "Local",
                 prompt="a friendly chatbot", 
                 model=ChatOpenAI(model='gpt-3.5-turbo', temperature=0, cache=True), 
                 chat_memory_path=f"{database_path}chat_history.db", 
                 chat_cache_path=f"{database_path}chat_cache.db", 
                 user_data_source_file_path=None, 
                 personality_source_file_path=None, 
                 relation_source_file_path=None,
                 chat_memory_cache: Optional[int] = 3):
        
        """args:
            prompt: The user prompt
            model: LLM
            chat_memory_path: path for the database to store the chat memory
            chat_cache_path: path for the database to store the recent chat memory
            user_data_source_file_path: path for the database to store the user data
            personality_source_file_path: path for the database to store the agent personality and history data
            relation_source_file_path: path for the database to store the relationship between the agent and other characters
            chat_memory_cache: The model feeds the most recently this number of chat history into itself
        """
        self.sessionID = sessionID
        self.prompt = prompt
        self.model = model
        self.output_parser = StrOutputParser()
        self.chat_memory_path = chat_memory_path
        self.chat_cache_path = chat_cache_path
        self.chat_memory_cache = chat_memory_cache * 2  # Including user input and AI response

        self.user_database_path = f'{database_path}user_db'
        self.personality_database_path = f'{database_path}agent_db'
        self.relation_database_path = f'{database_path}relation_db'
        
        self.user_data_source_file_path = user_data_source_file_path
        self.personality_source_file_path = personality_source_file_path
        self.relation_source_file_path = relation_source_file_path

        # Initialize memory using the provided path
        self.memory, self.cache = self.create_chat_memory()

        # Initialize the user database
        self.user_db = self.initialize_user_database()

    """The following methods are related to Chat memory"""
    def prune_cache(self):
        """Prune the cache to keep only the most recent `self.chat_memory_cache` messages."""
        all_cached_messages = self.cache.messages
        if len(all_cached_messages) > self.chat_memory_cache:
            # Keep only the most recent messages
            recent_messages = all_cached_messages[-self.chat_memory_cache:]
            self.cache.clear()  # Clear the cache
            for msg in recent_messages:
                self.cache.add_message(msg)  # Re-add the recent messages to the cache
                
    def create_chat_memory(self):
        
        # Define the SQLite database for chat history
        chat_memory_database = SQLChatMessageHistory(
            session_id=self.sessionID,
            connection=f'sqlite:///{self.chat_memory_path}',
            table_name='assistant'
        )
        
        # Create a cache database to store recent conversations
        chat_memory_cache = SQLChatMessageHistory(
            session_id=self.sessionID,
            connection=f'sqlite:///{self.chat_cache_path}',
            table_name='assistant'
        )

        return chat_memory_database, chat_memory_cache

    """ The following methods are related to databases"""
    def initialize_user_database(self):
        # Check if the user database path is provided
        if not self.user_data_source_file_path:
            print("Warning: User data source file path is not provided. Creating an empty user database.")
            user_db = AgentDatabase(path=self.user_database_path, 
                                    description='User data and information', 
                                    allow_dangerous_deserialization=True)
            user_db.create_database()
        else:
            user_db = AgentDatabase(path=self.user_database_path, 
                                    description='User data and information', 
                                    allow_dangerous_deserialization=True)
            user_db.create_database()
            user_db.add_context_by_document(file_path=self.user_data_source_file_path)
        
        return user_db
    
    def create_database_tools(self) -> list:
        tools = []

        # Check if the personality database path is provided
        if not self.personality_source_file_path:
            print("Warning: Personality data source file path is not provided. Creating an empty personality database.")
            anon_db = AgentDatabase(path=self.personality_database_path, 
                                    description='Agent data and information', 
                                    allow_dangerous_deserialization=True)
            anon_db.create_database()
        else:
            anon_db = AgentDatabase(path=self.personality_database_path, 
                                    description='Agent data and information', 
                                    allow_dangerous_deserialization=True)
            anon_db.create_database()
            anon_db.add_context_by_document(file_path=self.personality_source_file_path)

        # Check if the relation database path is provided
        if not self.relation_source_file_path:
            print("Warning: Relation data source file path is not provided. Creating an empty relation database.")
            relation_db = AgentDatabase(path=self.relation_database_path, 
                                        description='The relation of agent and other characters', 
                                        allow_dangerous_deserialization=True)
            relation_db.create_database()
        else:
            relation_db = AgentDatabase(path=self.relation_database_path, 
                                        description='The relation of agent and other characters', 
                                        allow_dangerous_deserialization=True)
            relation_db.create_database()
            relation_db.add_context_by_document(file_path=self.relation_source_file_path)

        # Create the tool for retrieving information from the user dataset
        user_tool_prompt = """
            當你需要參考使用者的個人資料來回應問題時，可以使用這個資料庫。
            這裡包含了使用者的基本資訊、興趣、以及過往與你的互動紀錄，幫助你提供更個性化的回應。
            """   
        user_tool = DatabaseRetrievalTool(
            database=self.user_db,
            name="retrieve_user_info",
            description=user_tool_prompt
        ).create_tool()
        tools.append(user_tool)

        # Create the tool for retrieving information from the agent (character) dataset
        agent_tool_prompt = """
            當使用者問到關於你個人的外型、資訊、個性，或是你的過往經歷和個人生活時，
            你可以使用這個資料庫來尋找答案。這將幫助你更完美地扮演千早愛音，保持角色的一致性。
            每一次回答問題時，都要使用retrieve_agent_info這個工具來檢查是否有不一致。如果不一致，你必須以此工具回傳為準
            """
        agent_tool = DatabaseRetrievalTool(
            database=anon_db,
            name="retrieve_agent_info",
            description=agent_tool_prompt
        ).create_tool()
        tools.append(agent_tool)

        # Create the tool for retrieving information from the relation dataset
        relation_tool_prompt = """
            這個資料庫記錄了你與以下人物的資訊:
            1. 樂隊成員: 長崎爽世(Soyorin、長崎素世)、椎名立希(Rikki)、高松燈(Tomori)、要樂奈(野貓)
            2. 偶像: 祐天寺若麥(喵夢、喵夢親、Nyamuchi)、三角初華
            3. 朋友: 豐川祥子、若葉睦、八幡海鈴
            4. 親人: 爸爸，媽媽
            之間的關係和共同經歷。當你需要回應與這些人際關係相關的問題時，可以在這裡找到有用的資訊。
            
            同時，這個資料庫也存放了以下資訊:
            1. 你在樂隊MyGO!!!!!的經歷
            2. 你對樂隊Crychic的了解
            3. 你對樂隊Ave Mujica的認知
            
            這些資訊可以幫助你更好地扮演千早愛音。
            """
        relation_tool = DatabaseRetrievalTool(
            database=relation_db,
            name="retrieve_relation_info",
            description= relation_tool_prompt
        ).create_tool()
        tools.append(relation_tool)

        # Create the tool for writing information into the user database
        write_to_user_db_tool_instance = WriteToUserDBTool(user_db=self.user_db)
        tools.append(write_to_user_db_tool_instance.create_tool())

        return tools

    """The following methods are related to tools bind to the agent"""
    def create_tools(self) -> list:
        tools = []

        # Retrieve the model name
        model_name = getattr(self.model, 'model_name', None)

        # Conditionally add tools based on the model type
        if model_name in ["gpt-4o-mini", "gpt-4o"]:
            image_caption_instance = MultimodalImageCaption()
        else:
            image_caption_instance = ImageCaption()
            
        tools.append(image_caption_instance.create_tool())
        
        # Create instances of each tool and add them to the list
        duckduckgo_search_tool_instance = DuckDuckGoSearchTool(num_results=10)
        tools.append(duckduckgo_search_tool_instance.create_tool())

        google_search_tool_instance = GoogleSearchTool()
        tools.append(google_search_tool_instance.create_tool())

        image_generator_tool_instance = ImageGeneratorTool(size='1024x1024', quality='hd')
        tools.append(image_generator_tool_instance.create_tool())

        # weather_tool_instance = WeatherTool()
        # tools.append(weather_tool_instance.create_tool())

        youtube_tool_instance = YouTubeTool(embeddings_model=openai_embeddings)
        tools.append(youtube_tool_instance.create_tool())

        pdf_retriever_tool_instance = PDFRetrieverTool(embeddings_model=openai_embeddings)
        tools.append(pdf_retriever_tool_instance.create_tool())

        office_tool_instance = OfficeFileTool(embeddings_model=openai_embeddings)
        tools.append(office_tool_instance.create_tool())

        web_tool_instance = WebPageRetrieverTool()
        tools.append(web_tool_instance.create_tool())

        txt_tool_instance = TXTRetrieverTool()
        tools.append(txt_tool_instance.create_tool())

        md_tool_instance = MarkdownRetrieverTool()
        tools.append(md_tool_instance.create_tool())

        # code_tool_instance = CodeRetrieverTool()
        # tools.append(code_tool_instance.create_tool())

        return tools

    """The following methods are for chatbot itself"""
    def create_chatbot(self):
        # Chain combining the user's prompt with the conversation memory
        agent_prompt = ChatPromptTemplate.from_messages([
            ("system", self.prompt),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad")])

        # Create the tools and agent executor
        tools = self.create_tools() + self.create_database_tools()
        agent = create_openai_tools_agent(llm=self.model, tools=tools, prompt=agent_prompt)
        agent_executor = AgentExecutor(agent=agent, tools=tools)

        ##################### DEBUG CODE ###############################
        if DEBUG:
            agent_executor.verbose = True  # debug
        ################################################################
        
        agent_with_chat_history = RunnableWithMessageHistory(agent_executor,
                                                             lambda session_id: self.cache,
                                                             input_messages_key="input",
                                                             history_messages_key="chat_history")

        return agent_with_chat_history
        
    def handle_tool_error(self, error):
        return error_general(str(error))
