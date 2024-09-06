import os
import json
import faiss
import random
import string
from typing import List, Dict
from pydantic import BaseModel, Field

from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter, RecursiveJsonSplitter

from langchain_community.docstore.in_memory import InMemoryDocstore
from langchain_community.document_loaders import PyPDFLoader, UnstructuredFileLoader

from langchain_core.tools import StructuredTool
from langchain_core.pydantic_v1 import BaseModel, Field

from config import CHUNK_SIZE, CHUNK_OVERLAP, openai_embeddings

# 給agent用的資料庫類別實作

class AgentDatabase:
    def __init__(self, path: str, description: str, allow_dangerous_deserialization: bool = False):
        self.path = path
        self.description = description
        self.embeddings_model = openai_embeddings
        self.text_splitter = RecursiveCharacterTextSplitter(separators=['\n'], chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
        self.json_splitter = RecursiveJsonSplitter(max_chunk_size=CHUNK_SIZE)
        self.database = FAISS(embedding_function=self.embeddings_model, 
                              index=faiss.IndexFlatL2(len(self.embeddings_model.embed_query(" "))), 
                              docstore=InMemoryDocstore(), 
                              index_to_docstore_id={})

    def generate_random_id(self, length: int = 10) -> str:
        """Generate a random string of English letters and numbers."""
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

    def create_database(self):
        # Save the FAISS database to the specified path
        self.database.save_local(self.path)

    def add_context_by_document(self, file_path: str):
        file_extension = os.path.splitext(file_path)[-1].lower()
        
        if file_extension == '.pdf':
            loader = PyPDFLoader(file_path)
        elif file_extension == '.json':
            self.add_context_by_json(json_file_path=file_path)
            return
        else:
            loader = UnstructuredFileLoader(file_path)
            
        docs = loader.load()
        chunks = self.text_splitter.split_documents(docs)
        ids = [self.generate_random_id() for _ in chunks]  # Generate random IDs for each chunk
        self.database.add_documents(documents=chunks, ids=ids)
        self.create_database()

    def add_context_by_json(self, json_file_path: str):
        """
            Since there would be ASCII issues using RecursiveJsonSplitter,
            I implement like this
        """
        with open(json_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # text = json.dumps(data, ensure_ascii=False)
            chunks = self.json_splitter.create_documents(texts = [data], convert_lists=True)
            ids = [self.generate_random_id() for _ in chunks]  # Generate random IDs for each chunk
            self.database.add_documents(chunks, ids=ids)
            self.create_database()

    def add_context_by_string(self, text: str):
        chunks = self.text_splitter.split_text(text)
        ids = [self.generate_random_id() for _ in chunks]  # Generate random IDs for each chunk
        self.database.add_texts(chunks, ids=ids)
        self.create_database()

    def retrieve_first_n_contexts(self, n: int = 5) -> List[Dict]:
        """
        Retrieves the first n contexts/documents from the FAISS database.

        :param n: Number of contexts to retrieve.
        :return: List of the first n documents.
        """
        retriever = self.database.as_retriever(search_type="similarity", search_kwargs={"k": n})
        return retriever.get_relevant_documents(" ")  # Fetch documents using a dummy query

    def retrieve_most_relevant(self, query: str, n: int = 5) -> List[Dict]:
        retriever = self.database.as_retriever(search_type="similarity", search_kwargs={"k": n})
        return retriever.get_relevant_documents(query)

    def delete_most_relevant(self, query: str, n: int = 5):
        """
            Up to date (2024/08/16), FAISS does not implement any functions to delete Documents. 
            Nor does it provide any method to retrieve the id of a Document
            We left this implementation until Meta add relative feature
            However, we provide pseudo codes below:
        """
        pass
        # n = min(n, 10)  # Limit deletion to at most 10 documents

        # # Retrieve the most relevant documents
        # retriever = self.database.as_retriever(search_type="similarity", search_kwargs={"k": n})
        # documents = retriever.get_relevant_documents(query)

        # print("The following documents are about to be deleted:")
        # ids_to_delete = []
        # for doc in documents:
        #     print(f"Document ID: {doc.metadata['id']}, Content: {doc.page_content}")
        #     ids_to_delete.append(doc.metadata['id'])

        # confirmation = input(f"Are you sure you want to delete these {n} documents? (yes/no): ")
        # if confirmation.lower() == 'yes':
        #     if ids_to_delete:
        #         self.database.delete(ids=ids_to_delete) # No implementation
        #         self.create_database()  # Save the updated state of the database
        #         print(f"{len(ids_to_delete)} documents have been deleted.")
        #     else:
        #         print("No documents were found to delete.")
        # else:
        #     print("Deletion canceled.")

    def clean_database(self):
        print("WARNING: You are about to permanently delete all data in the database.")
        confirmation = input("Are you sure you want to proceed? Type 'delete' to confirm: ")

        if confirmation.lower() == 'delete':
            # Re-initialize the FAISS database
            self.database = FAISS(embedding_function=self.embeddings_model, 
                                  index=faiss.IndexFlatL2(len(self.embeddings_model.embed_query(" "))), 
                                  docstore=InMemoryDocstore(), 
                                  index_to_docstore_id={})
            self.create_database()
            print("The FAISS database has been cleared and re-initialized.")
        else:
            print("Database cleaning canceled.")

    def get_database_length(self) -> int:
        """
        Returns the number of documents in the FAISS database.

        :return: The number of documents in the database.
        """
        return len(self.database.index_to_docstore_id)
    
# 資料庫查詢工具

class DatabaseRetrievalTool:
    class RetrievalInput(BaseModel):
        query: str = Field(description="The query to retrieve information from the database.")

    def __init__(self, database: AgentDatabase, name: str, description: str, n: int = 5):
        self.database = database
        self.name = name
        self.description = description
        self.n = n

    def retrieve_information(self, query: str) -> str:
        # Retrieve the most relevant documents based on the query
        relevant_docs = self.database.retrieve_most_relevant(query=query, n=self.n)
        
        # Format the retrieved documents for output
        return '\n'.join([doc.page_content for doc in relevant_docs])

    def create_tool(self):
        # Create and return the StructuredTool instance
        return StructuredTool.from_function(
            func=self.retrieve_information,
            name=self.name,
            description=self.description,
            args_schema=self.RetrievalInput
        )

# 用戶資料庫寫入工具

class WriteToUserDBTool:
    class WriteToUserDBInput(BaseModel):
        information: str = Field(description="需要保存到用戶資料庫的資訊")

    def __init__(self, user_db: AgentDatabase):
        """args:
            user_db: The user database where the information will be stored
        """
        self.user_db = user_db

    def write_information(self, information: str):
        """Writes the given information into the user database."""
        self.user_db.add_context_by_string(information)
        return "信息已成功保存到用戶資料庫。"

    def create_tool(self):
        description = """
            這個工具不需要每一次對話都使用。只有在對話中使用者提到了關於使用者自身的訊息（如：名字，個人資訊，個性，喜好，經歷等等）
            關於使用者的機密資訊，例如帳號，密碼，信用卡資料等絕對不可以使用這個工具輸入到資料庫中。
        """
        return StructuredTool.from_function(
            func=self.write_information,
            name="write-to-user-db",
            description=description,
            args_schema=self.WriteToUserDBInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。請稍後再試。"
