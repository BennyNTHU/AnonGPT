import os
import base64
import random
import shutil
import string
import requests
import youtube_dl

from PIL import Image
from io import BytesIO
from openai import OpenAI
from typing import List, Dict
from pydantic import BaseModel, Field
from IPython.display import Image as IPImage, display
from transformers import BlipProcessor, BlipForConditionalGeneration

from langchain_chroma import Chroma
from langchain_openai import ChatOpenAI
from langchain.tools import StructuredTool
from langchain.chains import GraphCypherQAChain
from langchain.text_splitter import HTMLHeaderTextSplitter, Language, MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from langchain_community.vectorstores import FAISS
from langchain.vectorstores.base import VectorStoreRetriever

from langchain_community.graphs import Neo4jGraph
from langchain_community.tools import YouTubeSearchTool

from langchain_community.document_loaders.text import TextLoader
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from langchain_community.utilities.dalle_image_generator import DallEAPIWrapper
from langchain_community.document_loaders import PyPDFLoader, UnstructuredFileLoader

from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import StructuredTool, ToolException

from config import CHUNK_SIZE, CHUNK_OVERLAP, DEBUG, TEMPERATURE, working_dir, output_dir, openai_embeddings

"""
每個工具都由以下四個要素組成：
1. 一個class來指定工具參數
2. 一個函式，實作該工具的功能
3. 一個`StructuredTool`物件將工具打包起來
4. 一個使用該工具的prompt
"""



# Duck Duck Go搜尋工具

class DuckDuckGoSearchTool:
    class SearchRun(BaseModel):
        query: str = Field(description="給搜尋引擎的搜尋關鍵字, 你可以使用繁體中文、日文、英文搜尋")
        num_results: int = Field(default=10, description="要檢索的結果數量")

    def __init__(self, num_results: int = 10):
        self.num_results = num_results
        self.search = DuckDuckGoSearchAPIWrapper()  # Initialize the DuckDuckGo search API wrapper

    def duckduckgo_search(self, query: str, num_results: int = None) -> List[dict]:
        if num_results is None:
            num_results = self.num_results
        
        results = self.search.results(query, num_results)
        return [{"title": result["title"], 
                 "snippet": result["snippet"], 
                 "link": result["link"]} 
                for result in results]
        
    def create_tool(self):
        # Create and return the StructuredTool instance
        return StructuredTool.from_function(
            func=self.duckduckgo_search,
            name="ddg-search",
            description="如果你有不知道的東西，且google搜尋引擎耗時太久或斷線的話，可以使用此工具搜尋。",
            args_schema=self.SearchRun,
            handle_tool_error=self.handle_tool_error)

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。"
    
# Google搜尋工具

class GoogleSearchTool:
    class SearchRun(BaseModel):
        query: str = Field(description="給搜尋引擎的搜尋關鍵字, 你可以使用繁體中文、日文、英文搜尋")
        num_pages: int = Field(default=10, description="要檢索的結果數量")

    def __init__(self, num_pages: int = 10):
        self.num_pages = num_pages
        self.api_key = os.environ['GOOGLE_JSON_API']
        self.search_engine_id = os.environ['GOOGLE_SEARCH_ENGINE_ID']

        if not self.api_key or not self.search_engine_id:
            raise ValueError("Google API key and Search Engine ID must be set as environment variables.")

    def google_search(self, query: str, num_pages: int = None) -> List[dict]:
        if num_pages is None:
            num_pages = self.num_pages
            
        search_results = []
        for page in range(num_pages):
            start = page * 10 + 1  # Start from 1 for first page, 11 for second, etc.
            url = f"https://www.googleapis.com/customsearch/v1?q={query}&start={start}&key={self.api_key}&cx={self.search_engine_id}"
            response = requests.get(url)
            if response.status_code == 200:
                data = response.json()
                for item in data.get('items', []):
                    title = item.get('title', 'No title')
                    link = item.get('link', 'No link')
                    snippet = item.get('snippet', 'No snippet')
                    search_results.append({"title": title, "link": link, "snippet": snippet})
            else:
                raise ToolException(f"Google API returned an error: {response.status_code}, {response.text}")
        return search_results

    def create_tool(self):
        # Create and return the StructuredTool instance
        return StructuredTool.from_function(
            func=self.google_search,
            name="GoogleSearch",
            description="使用Google的自定義搜索JSON API進行網頁搜尋並返回結果。請確保Google API密鑰和搜索引擎ID已設定。",
            args_schema=self.SearchRun,
            handle_tool_error=self.handle_tool_error)

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。"
    
# 繪圖工具: 統一使用DALLE-3，因為我覺得DALLE-2畫得太難看了

class ImageGeneratorTool:
    class GeneratorImageInput(BaseModel):
        msg: str = Field(description="給DALLE-3生成圖片所用的提示(prompt)")
    
    def __init__(self, size: str = '1024x1024', quality: str = 'hd'):
        self.image_generator = DallEAPIWrapper(
            model='dall-e-3',
            api_key=os.environ['OPENAI_API_KEY'],
            size=size,
            quality=quality
        )

    def generator_image(self, msg: str) -> str:
        # Run the image generation tool to get the image URL
        urls = self.image_generator.run(msg)
        
        # Download the image from the URL
        response = requests.get(urls)
        
        # Check if the request was successful
        if response.status_code == 200:
            # Create an IPython Image object
            ip_image = IPImage(response.content)
            
            # Display the image
            display(ip_image)
            
            # Generate a random string of 10 characters
            random_string = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
            
            # Create a valid filename with the random string
            image_filename = output_dir + f"{random_string}.png"
            
            # Convert the IPython Image to a PIL Image and save it
            pil_image = Image.open(BytesIO(response.content))
            pil_image.save(image_filename)
            
            print(f"[系統訊息:Image saved as {image_filename}]")
            
            return f'[系統訊息:已使用{msg}生成相關圖片，並已保存為 {image_filename}]'
        else:
            return f"[系統訊息:Failed to download image, status code: {response.status_code}]"

    def create_tool(self):
        # Create and return the StructuredTool instance
        return StructuredTool.from_function(
            func=self.generator_image,
            name="generator_image",
            description="根據使用者的描述，先自行寫一段適當的prompt，並使用DALLE-3模型生成圖片。",
            args_schema=self.GeneratorImageInput,
            handle_tool_error=self.handle_tool_error)

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。這可能是由於網路問題或是使用者的prompt包含敏感詞彙(雖然OpenAI的敏感詞彙判定有時過於嚴格)"

# 天氣查詢

class WeatherTool:
    class WeatherInput(BaseModel):
        city: str = Field(description="台灣縣市, 使用繁體中文。例如不可出現'台'而是要使用'臺'")

    def __init__(self):
        pass

    def get_weather(self, city: str):
        response = requests.get(
            'https://script.google.com/macros/s/'
            'AKfycbzmeU-mQXx7qjQSDjFCslQeT1OSU6HDRnRg9o3NmtZvD02DDhcO9RcK-'
            f'K2oOn0ZigX5/exec?city={city}'
        )
        if not response.json():
            raise ToolException("參數使用到簡體字, 請更改成繁體字：臺")
        return response.json()

    def create_tool(self):
        # Create and return the StructuredTool instance
        return StructuredTool.from_function(
            func=self.get_weather,
            name="weather-data",
            description="查詢並回傳台灣縣市天氣資料",
            args_schema=self.WeatherInput,
            handle_tool_error=self._handle_error
        )

    def _handle_error(self, error: ToolException) -> str:
        return error_general(f"在使用工具時遇到了問題：{error.args[0]}。使用者可能輸入不存在的縣市名稱，或是資料來源網站當機了")
    
# Youtube影片觀看

class YouTubeTool:
    class YouTubeInput(BaseModel):
        input_data: str = Field(description="YouTube連結或影片關鍵字，或是使用者的本地的影片檔案或是音訊檔案的路徑")
        query: str = Field(description="使用者想從影片或音訊中得到的資訊")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}youtube_db"):
        self.client = OpenAI()
        self.text_splitter = RecursiveCharacterTextSplitter(separators=[' '], chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def youtube_search(self, keyword: str) -> str:
        tool = YouTubeSearchTool()
        result = tool.invoke(keyword)
        urls = eval(result)
        urls = [url.split('&')[0] for url in urls]
        return urls[0] if urls else None

    def download_video(self, url: str) -> str:
        ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'm4a',
                'preferredquality': '192',
            }],
            'outtmpl': f'{working_dir}%(title)s.%(ext)s',
        }

        with youtube_dl.YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info_dict).replace('.webm', '.m4a').replace('.mp4', '.m4a')
            return file_path

    def transcribe_audio(self, file_path: str) -> str:
        audio_file = open(file_path, "rb")
        transcript = self.client.audio.transcriptions.create(model="whisper-1", file=audio_file)
        return transcript.text

    def transcribe_and_embed(self, file_path: str) -> FAISS:
        # Transcribe the audio
        try:
            text = self.transcribe_audio(file_path)
        except Exception as e:
            raise ToolException(f"音訊轉錄失敗: {str(e)}")
        
        # Split the text into chunks
        text_chunks = self.text_splitter.split_text(text)
        
        # Embed the text and save to FAISS database
        db = FAISS.from_texts(text_chunks, self.embeddings_model)
        db.save_local(self.persist_directory)
        
        return db

    def process_video(self, input_data: str) -> VectorStoreRetriever:
        # Determine if input_data is a URL, a keyword, or a file path
        if "youtube.com" in input_data or "youtu.be" in input_data:
            video_url = input_data
        elif os.path.isfile(input_data):
            return self.transcribe_and_embed(input_data)
        else:
            video_url = self.youtube_search(input_data)

        if not video_url:
            raise ToolException("無法找到相關YouTube影片")

        # Download the video
        file_path = self.download_video(video_url)
        
        # Transcribe and embed the audio
        return self.transcribe_and_embed(file_path)
    
    def retriever_tool(self, input_data: str, query: str) -> str:
        db = self.process_video(input_data)
        retriever = db.as_retriever(search_type="similarity", search_kwargs={"k": 6})
        results = retriever.invoke(query)
        return "\n".join([result.page_content for result in results])
    
    def create_tool(self):
        description = ("""
            這個工具可以使用關鍵字或YouTube連結搜尋YouTube影片，下載影片，然後使用Whisper進行轉錄。
            轉錄的內容將儲存到資料庫中以供日後參考。
            此外，這個工具也可以處理本地的影片或音訊檔案，必要時將其轉換為音訊格式，並將轉錄的內容儲存到資料庫中。
            你可以從這個資料庫中檢索資訊來回答使用者的問題。
            當然，由於Whisper能處理音訊檔案，所以這個工具也可以拿來處理音訊檔。
        """)
        
        return StructuredTool.from_function(
            func=self.retriever_tool,
            name="youtube-retriever-tool",
            description=description,
            args_schema=self.YouTubeInput,
            handle_tool_error=self._handle_error
        )

    def _handle_error(self, error: ToolException) -> str:
        return error_general(f"在使用工具時遇到了問題：{error.args[0]}。可能的原因有: 1.使用者輸入錯誤的路徑 2.無法連上網路 3.在處理影片時遇到問題")
    
# PDF文件解析

class PDFRetrieverTool:
    class PDFInput(BaseModel):
        file_path: str = Field(description="PDF文件的URL或本地路徑。")
        query: str = Field(description="使用者希望從PDF文件中查詢的問題或內容。")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}PDF_db"):
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory

        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_pdf(self, file_path: str):
        # Load the PDF
        loader = PyPDFLoader(file_path)
        docs = loader.load()

        # Split the documents into chunks
        text_splitter = RecursiveCharacterTextSplitter(separators=['\n'], chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
        chunks = text_splitter.split_documents(docs)

        # Create or load a vector store (e.g., Chroma)
        vector_store = Chroma.from_documents(
            documents=chunks,
            embedding=self.embeddings_model,
            persist_directory=self.persist_directory
        )

        return vector_store

    def create_retriever(self, file_path: str, query: str) -> List[Dict]:
        # Load and process the PDF
        vector_store = self.load_and_process_pdf(file_path)

        # Create a retriever from the vector store
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 6})

        # Retrieve the most relevant chunks based on the query
        relevant_docs = retriever.invoke(query)
        
        return relevant_docs

    def create_tool(self):
        description = (
            """
                只有當使用者上傳的文件是以.pdf結尾時才可以使用此工具
                這個工具可以從本地或網路上的PDF文件中檢索與使用者的問題或查詢最相關的資訊。
                使用者提供文件的路徑或URL，以及希望查詢的問題或內容，工具會返回與之相關的結果。
            """
        )
        
        return StructuredTool.from_function(
            func=self.create_retriever,
            name="retriever_for_PDF_files",
            description=description,
            args_schema=self.PDFInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。"
    
# MS Office文件解析

class OfficeFileTool:
    class OfficeFileInput(BaseModel):
        file_path: str = Field(description="Microsoft Word、Excel或PowerPoint文件的本地路徑。")
        file_type: str = Field(description="文件的類型。支持'word'、'excel'、'ppt'。")
        query: str = Field(description="使用者希望從Microsoft Office文件中查詢的問題或內容。")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=working_dir + "office_db"):
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory

        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_file(self, file_path: str, file_type: str):
        # Load the document
        loader = UnstructuredFileLoader(file_path)
        docs = loader.load()

        # Choose appropriate text splitter based on file type
        if file_type == 'word':
            text_splitter = RecursiveCharacterTextSplitter(
                separators=[
                    "第[一二三四五六七八九十]+章", "第[一二三四五六七八九十]+節",  # Chinese chapters and sections
                    r"\d-\d+", r"\d-\d+",  # Section numbers like "1-1", "2-1"
                    "\n", "\n\n",  # New lines
                    "，", "。", ",", "."  # Chinese and English punctuation
                ],
                is_separator_regex=True,
                chunk_size=CHUNK_SIZE,
                chunk_overlap=10
            )
        elif file_type == 'excel':
            text_splitter = RecursiveCharacterTextSplitter(
                separators=["\n\n\n"],
                chunk_size=CHUNK_SIZE,
                chunk_overlap=0
            )
        elif file_type == 'ppt':
            text_splitter = RecursiveCharacterTextSplitter(
                separators=["\n\n"],
                chunk_size=CHUNK_SIZE,
                chunk_overlap=CHUNK_OVERLAP
            )
        else:
            raise ValueError("Unsupported file type. Please use 'word', 'excel', or 'ppt'.")

        # Split the documents into chunks
        splits = text_splitter.split_documents(docs)

        # Create or load a vector store (e.g., FAISS)
        vector_store = FAISS.from_documents(splits, self.embeddings_model)
        vector_store.save_local(self.persist_directory, index_name=file_type)
        
        # Reload the vector store to ensure it's correctly saved
        new_db = FAISS.load_local(
            self.persist_directory,
            index_name=file_type,
            embeddings=self.embeddings_model,
            allow_dangerous_deserialization=True
        )

        return new_db

    def create_retriever(self, file_path: str, file_type: str) -> VectorStoreRetriever:
        # Load and process the office file
        db = self.load_and_process_file(file_path, file_type)

        # Create a retriever from the vector store
        retriever = db.as_retriever(search_type="similarity", search_kwargs={"k": 6})
        
        return retriever

    def retriever_tool(self, file_path: str, file_type: str, query: str) -> List[str]:
        # Create the retriever
        retriever = self.create_retriever(file_path, file_type)
        
        # Perform the retrieval with the query
        docs = retriever.invoke(query)
        return [doc.page_content for doc in docs]

    def create_tool(self):
        return StructuredTool.from_function(
            func=self.retriever_tool,
            name="office-file-retriever-tool",
            description="處理Microsoft Word、Excel或PowerPoint文件並從生成的數據庫中檢索答案",
            args_schema=self.OfficeFileInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。"

# Neo4j Knowledge Graph查詢

class Neo4jGraphTool:
    class GraphQueryInput(BaseModel):
        query: str = Field(description="要查詢的Cypher語句或自然語言問題")

    def __init__(self, url: str, username: str, password: str, chat_model, top_k: int = 4, exclude_types: list = None):
        self.graph = Neo4jGraph(url=url, username=username, password=password)
        self.chat_model = chat_model
        self.top_k = top_k
        self.exclude_types = exclude_types or []

    def refresh_schema(self):
        self.graph.refresh_schema()

    def retriever_tool(self, query: str) -> str:
        if self.exclude_types:
            cypher_chain = GraphCypherQAChain.from_llm(
                graph=self.graph,
                llm=self.chat_model,
                exclude_types=self.exclude_types,
                top_k=self.top_k,
                verbose=True
            )
        else:
            cypher_chain = GraphCypherQAChain.from_llm(
                graph=self.graph,
                llm=self.chat_model,
                top_k=self.top_k,
                verbose=True
            )

        response = cypher_chain.invoke({"query": query})
        return response.get('result', '無法獲得結果')

    def create_tool(self):
        return StructuredTool.from_function(
            func=self.retriever_tool,
            name="neo4j-graph-retriever-tool",
            description="從Neo4j圖數據庫中檢索並回答問題",
            args_schema=self.GraphQueryInput,
            handle_tool_error=self.handle_tool_error
        )

    def print_schema(self):
        print(self.graph.schema)
        
    def handle_tool_error(self, error):
        return f"在使用工具時遇到了問題：{str(error)}。"

# 讀取圖片

class ImageCaption:
    class ImageCaptionInput(BaseModel):
        image_path_or_url: str = Field(description="圖片的URL或本地路徑")
        query: str = Field(description="使用者想從這張圖片中得到的資訊", default="這張圖片描述了什麼?")

    def __init__(self, caption_model=None, processor=None):
        """ args:
            caption_model: The AI model to caption an image (BlipForConditionalGeneration).
            processor: The processor used to preprocess images for the caption model (BlipProcessor).
        """
        self.caption_model = caption_model if caption_model else BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
        self.processor = processor if processor else BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")

    def load_image(self, image_path_or_url: str) -> Image.Image:
        """Loads an image from a path or a URL."""
        if image_path_or_url.startswith('http://') or image_path_or_url.startswith('https://'):
            response = requests.get(image_path_or_url)
            image = Image.open(BytesIO(response.content))
        else:
            image = Image.open(image_path_or_url)

        # Resize the image while preserving the aspect ratio
        max_size = 500
        image.thumbnail((max_size, max_size), Image.LANCZOS)
        
        return image

    def generate_caption(self, image: Image.Image) -> str:
        """Generates a caption for the given image."""
        inputs = self.processor(images=image, return_tensors="pt")
        outputs = self.caption_model.generate(**inputs)
        caption = self.processor.decode(outputs[0], skip_special_tokens=True)
        return caption

    def image_caption(self, image_path_or_url: str, query: str = "這張圖片描述了什麼?") -> str:
        """Handles the process of generating an image caption based on the user's query."""
        try:
            # Load the image
            image = self.load_image(image_path_or_url)
            # Generate a caption
            caption = self.generate_caption(image)
            # For now, the query is ignored and the caption is returned directly
            # Further query-specific processing can be added if needed
            return caption
        except Exception as e:
            return self.handle_tool_error(e)

    def create_tool(self):
        return StructuredTool.from_function(
            func=self.image_caption,
            name="image-caption-tool",
            description="讀取圖片並提供描述。",
            args_schema=self.ImageCaptionInput,
            handle_tool_error=self.handle_tool_error
        )
        
    def handle_tool_error(self, error):
        return f"在使用圖片描述工具時遇到了問題：{str(error)}。"

# 多模態讀取圖片

class MultimodalImageCaption:
    class MultimodalImageCaptionInput(BaseModel):
        image_path_or_url: str = Field(description="圖片的URL或本地路徑")
        query: str = Field(description="使用者想從這張圖片中得到的資訊", default="這張圖片描述了什麼?")

    def __init__(self, multimodal_llm=ChatOpenAI(model="gpt-4o-mini", temperature=TEMPERATURE)):
        """ 
        Args:
            multimodal_llm: A multimodal LLM, typically an instance of ChatOpenAI.
                            If not provided, defaults to GPT-4o-mini.
        """
        self.multimodal_llm = multimodal_llm

    def preprocess_image(self, image_path: str) -> str:
        """Loads and encodes a local image in Base64."""
        with open(image_path, "rb") as image_file:
            encoded_image = base64.b64encode(image_file.read()).decode("utf-8")
        return encoded_image

    def image_caption(self, image_path_or_url: str, query: str = "這張圖片描述了什麼?"):
        try:
            if image_path_or_url.startswith('http://') or image_path_or_url.startswith('https://'):
                # If it's a URL, handle as an image URL
                messages = [
                    {"role": "system", "content": "You are a helpful assistant that responds in Markdown."},
                    {"role": "user", "content": [
                        {"type": "text", "text": query},
                        {"type": "image_url", "image_url": {"url": image_path_or_url}}
                    ]}
                ]
            else:
                # Handle local image: encode as Base64
                encoded_image = self.preprocess_image(image_path_or_url)
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that responds in Markdown."},
                    {"role": "user", "content": [
                        {"type": "text", "text": query},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{encoded_image}"}
                        }
                    ]}
                ]

            ai_message = self.multimodal_llm.invoke(messages)
            return ai_message

        except Exception as e:
            return self.handle_tool_error(e)

    def create_tool(self):
        return StructuredTool.from_function(
            func=self.image_caption,
            name="multimodal-image-caption-tool",
            description="當你是一個多模態模型，且需要讀取圖片時，這個工具回提供給你適當的input讓你能夠用自己讀取圖片。",
            args_schema=self.MultimodalImageCaptionInput,
            handle_tool_error=self.handle_tool_error
        )

    @staticmethod
    def handle_tool_error(error):
        return f"在使用圖片描述工具時遇到了問題：{str(error)}。"

# 處理網頁

class WebPageRetrieverTool:
    class WebPageInput(BaseModel):
        url: str = Field(description="網站的URL。")
        query: str = Field(description="使用者希望從網站中查詢的問題或內容。")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}web_db"):
        """
        初始化 WebPageRetrieverTool。

        Args:
            embeddings_model: 用於生成嵌入的模型，默認為 OpenAIEmbeddings。
            persist_directory: 向量存儲的持久化目錄，默認為 working_dir/WebPage_db。
        """
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

        # 創建資料夾，如果不存在的話
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_webpage(self, url: str) -> Chroma:
        """
        從指定的URL加載並處理網頁內容，然後將其存儲在向量存儲中。

        Args:
            url: 網頁的URL。

        Returns:
            Chroma 向量存儲實例。
        """
        # 定義要基於哪些標題進行分割
        headers_to_split_on = [("h1", "Header 1"),
                               ("h2", "Header 2"),
                               ("h3", "Header 3"),
                               ("h4", "Header 4")]

        # 初始化 HTMLHeaderTextSplitter
        html_splitter = HTMLHeaderTextSplitter(headers_to_split_on=headers_to_split_on)

        # 從 URL 分割文本
        html_header_splits = html_splitter.split_text_from_url(url)
        splits = self.text_splitter.split_documents(html_header_splits)

        # Generate a random string of 10 characters
        random_string = ''.join(random.choices(string.ascii_letters + string.digits, k=10))

        # 每個url創建一個資料夾用來加載向量存儲（例如 Chroma）
        vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings_model,
            persist_directory=self.persist_directory + f'/{random_string}/'
        )

        return vector_store

    def create_retriever(self, url: str, query: str) -> List[Dict]:
        """
        根據用戶的查詢從指定的URL中檢索相關資訊。

        Args:
            url: 網頁的URL。
            query: 使用者的查詢。

        Returns:
            包含相關資訊的文檔列表。
        """

        # 加載並處理網頁
        vector_store = self.load_and_process_webpage(url)

        # 從向量存儲創建檢索器
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 60})

        # 根據查詢檢索最相關的文本片段
        relevant_docs = retriever.invoke(query)

        return relevant_docs

    def create_tool(self):
        """
        創建一個 StructuredTool，用於與代理程式集成。

        Returns:
            StructuredTool 實例。
        """
        description = (
            """
                當使用者的輸入中含有網址時可以使用此工具瀏覽網頁
                這個工具可以從指定的網站URL中檢索與使用者的問題或查詢最相關的資訊。
                使用者提供網站的URL，以及希望查詢的問題或內容，工具會返回與之相關的結果。
            """
        )
        
        return StructuredTool.from_function(
            func=self.create_retriever,
            name="retriever_for_WebPage",
            description=description,
            args_schema=self.WebPageInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        """
        處理工具使用過程中出現的錯誤。

        Args:
            error: 錯誤對象。

        Returns:
            格式化的錯誤訊息。
        """
        return f"在使用工具時遇到了問題：{str(error)}。可能是由於使用者提供了錯誤的URL等因素造成的"

# 文字文件檔案閱覽器

class TXTRetrieverTool:
    class TXTInput(BaseModel):
        file_path: str = Field(description="本地的.txt文件路徑")
        query: str = Field(description="使用者希望從.txt文件中查詢的問題或內容")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}txt_db"):
        """
        初始化 TXTRetrieverTool。

        Args:
            embeddings_model: 用於生成嵌入的模型，默認為 OpenAIEmbeddings。
            persist_directory: 向量存儲的持久化目錄，默認為 working_dir/txt_db。
        """
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

        # 創建資料夾，如果不存在的話
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_txt(self, file_path: str) -> Chroma:
        """
        加載並處理指定的.txt文件，然後將其存儲在向量存儲中。

        Args:
            file_path: .txt文件的路徑。

        Returns:
            Chroma 向量存儲實例。
        """
        # 加載文本文件
        loader = TextLoader(file_path)
        docs = loader.load()

        # 分割文檔為片段
        splits = self.text_splitter.split_documents(docs)

        # 創建或加載向量存儲（例如 Chroma）
        vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings_model,
            persist_directory=self.persist_directory
        )

        return vector_store

    def create_retriever(self, file_path: str, query: str) -> List[Dict]:
        """
        根據用戶的查詢從指定的.txt文件中檢索相關資訊。

        Args:
            file_path: 本地.txt文件的路徑。
            query: 使用者的查詢。

        Returns:
            包含相關資訊的文檔列表。
        """
        # 加載並處理.txt文件
        vector_store = self.load_and_process_txt(file_path)

        # 從向量存儲創建檢索器
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 6})

        # 根據查詢檢索最相關的文本片段
        relevant_docs = retriever.invoke(query)

        return relevant_docs

    def create_tool(self):
        """
        創建一個 StructuredTool，用於與代理程式集成。

        Returns:
            StructuredTool 實例。
        """
        description = (
            """
                這個工具可以從本地的.txt文件中檢索與使用者的問題或查詢最相關的資訊。
                使用者提供.txt文件的路徑，以及希望查詢的問題或內容，工具會返回與之相關的結果。
                當使用者上傳的文件的副檔名為'cpp', 'go', 'java', 'kt', 'js', 'ts', 'php', 'proto', 'py', 'rst', 'rb' ,'rs', 'scala' ,'swift',
                'tex', 'html', 'sol', 'cs', 'cbl', 'c', 'lua', 'pl', 'hs', 'ex'時，也必須使用這個工具
            """
        )
        
        return StructuredTool.from_function(
            func=self.create_retriever,
            name="retriever_for_TXT_files",
            description=description,
            args_schema=self.TXTInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        """
        處理工具使用過程中出現的錯誤。

        Args:
            error: 錯誤對象。

        Returns:
            格式化的錯誤訊息。
        """
        return f"在使用工具時遇到了問題：{str(error)}。可能是由於使用者提供了錯誤的路徑等因素造成的"

# Markdown檔案閱覽器

class MarkdownRetrieverTool:
    class MarkdownInput(BaseModel):
        file_path: str = Field(description="本地的.md文件路徑")
        query: str = Field(description="使用者希望從.md文件中查詢的問題或內容")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}markdown_db"):
        """
        初始化 MarkdownRetrieverTool。

        Args:
            embeddings_model: 用於生成嵌入的模型，默認為 OpenAIEmbeddings。
            persist_directory: 向量存儲的持久化目錄，默認為 working_dir/markdown_db。
        """
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory
        # 定義基於標題的分割
        self.headers_to_split_on = [("#", "Header 1"),
                                    ("##", "Header 2"),
                                    ("###", "Header 3")]
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
        self.md_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=self.headers_to_split_on, strip_headers=False)

        # 創建資料夾，如果不存在的話
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_markdown(self, file_path: str) -> Chroma:
        """
        加載並處理指定的.md文件，然後將其存儲在向量存儲中。

        Args:
            file_path: .md文件的路徑。

        Returns:
            Chroma 向量存儲實例。
        """
        # Open and read a Markdown file
        with open(file_path, 'r', encoding='utf-8') as file:
            markdown_content = file.read()
   
        # 使用 MarkdownHeaderTextSplitter 分割文檔
        md_header_splits = self.md_splitter.split_text(markdown_content)
        
        # 分割文檔為片段
        splits = self.text_splitter.split_documents(md_header_splits)

        # 創建或加載向量存儲（例如 Chroma）
        vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings_model,
            persist_directory=self.persist_directory
        )

        return vector_store

    def create_retriever(self, file_path: str, query: str) -> List[Dict]:
        """
        根據用戶的查詢從指定的.md文件中檢索相關資訊。

        Args:
            file_path: 本地.md文件的路徑。
            query: 使用者的查詢。

        Returns:
            包含相關資訊的文檔列表。
        """
        # 加載並處理.md文件
        vector_store = self.load_and_process_markdown(file_path)

        # 從向量存儲創建檢索器
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 6})

        # 根據查詢檢索最相關的文本片段
        relevant_docs = retriever.invoke(query)

        return relevant_docs

    def create_tool(self):
        """
        創建一個 StructuredTool，用於與代理程式集成。

        Returns:
            StructuredTool 實例。
        """
        description = (
            "這個工具可以從本地的.md文件中檢索與使用者的問題或查詢最相關的資訊。"
            "使用者提供.md文件的路徑，以及希望查詢的問題或內容，工具會返回與之相關的結果。"
        )
        
        return StructuredTool.from_function(
            func=self.create_retriever,
            name="retriever_for_Markdown_files",
            description=description,
            args_schema=self.MarkdownInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        """
        處理工具使用過程中出現的錯誤。

        Args:
            error: 錯誤對象。

        Returns:
            格式化的錯誤訊息。
        """
        return f"在使用工具時遇到了問題：{str(error)}。可能是由於使用者提供了錯誤的路徑等因素造成的"

# 程式碼閱讀器

class CodeRetrieverTool:
    """
        這個物件可以讓agent讀取程式碼。然而，實際測試過以後，發現`langchain.text_splitter.Language`
        的功能還非常不穩定，除此之外還有大量未實做的物件。因此在所有功能穩定前我們不會使用這個物件
        目前所有程式碼都先交由`TXTRetrieverTool`讀取
    """
    class CodeInput(BaseModel):
        file_path: str = Field(description="本地的程式碼文件路徑")
        query: str = Field(description="使用者希望從程式碼文件中查詢的問題或內容")

    def __init__(self, embeddings_model=openai_embeddings, persist_directory=f"{working_dir}code_db"):
        """
        初始化 CodeRetrieverTool。

        Args:
            embeddings_model: 用於生成嵌入的模型，默認為 OpenAIEmbeddings。
            persist_directory: 向量存儲的持久化目錄，默認為 working_dir/code_db。
        """
        self.embeddings_model = embeddings_model
        self.persist_directory = persist_directory
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

        # 創建資料夾，如果不存在的話
        if not os.path.exists(self.persist_directory):
            os.makedirs(self.persist_directory)
        else:
            shutil.rmtree(self.persist_directory)
            os.makedirs(self.persist_directory)

    def load_and_process_code(self, file_path: str) -> Chroma:
        """
        加載並處理指定的程式碼文件，然後將其存儲在向量存儲中。

        Args:
            file_path: 程式碼文件的路徑。

        Returns:
            Chroma 向量存儲實例。
        """

        file_extension_mapping = {
            'cpp': Language.CPP,
            'go': Language.GO,
            'java': Language.JAVA,
            'kt': Language.KOTLIN,
            'js': Language.JS,
            'ts': Language.TS,
            'php': Language.PHP,
            'proto': Language.PROTO,
            'py': Language.PYTHON,
            'rst': Language.RST,
            'rb': Language.RUBY,
            'rs': Language.RUST,
            'scala': Language.SCALA,
            'swift': Language.SWIFT,
            'tex': Language.LATEX,
            'html': Language.HTML,
            'sol': Language.SOL,
            'cs': Language.CSHARP,
            'cbl': Language.COBOL,
            'c': Language.C,
            'lua': Language.LUA,
            'pl': Language.PERL,
            'hs': Language.HASKELL,
            'ex': Language.ELIXIR
        }

        # 提取副檔名，確定程式語言
        file_extension = file_path.split('.')[-1]
        language_key = file_extension_mapping.get(file_extension)
        if language_key is None:
            raise ValueError(f"不支援的程式語言副檔名: {file_extension}")

        # 根據副檔名設定程式語言分割器
        code_splitter = RecursiveCharacterTextSplitter.from_language(
            language=file_extension_mapping[language_key],
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP
        )

        # 開啟並讀取程式碼文件
        with open(file_path, 'r', encoding='utf-8') as file:
            code_content = file.read()

        # 使用分割器分割程式碼文檔
        code_splits = code_splitter.create_documents(code_content)
        
        # 分割文檔為片段
        splits = self.text_splitter.split_documents(code_splits)

        # 創建或加載向量存儲（例如 Chroma）
        vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings_model,
            persist_directory=self.persist_directory
        )

        return vector_store

    def create_retriever(self, file_path: str, query: str) -> List[Dict]:
        """
        根據用戶的查詢從指定的程式碼文件中檢索相關資訊。

        Args:
            file_path: 本地程式碼文件的路徑。
            query: 使用者的查詢。

        Returns:
            包含相關資訊的文檔列表。
        """
        # 加載並處理程式碼文件
        vector_store = self.load_and_process_code(file_path)

        # 從向量存儲創建檢索器
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 6})

        # 根據查詢檢索最相關的文本片段
        relevant_docs = retriever.invoke(query)

        return relevant_docs

    def create_tool(self):
        """
        創建一個 StructuredTool，用於與代理程式集成。

        Returns:
            StructuredTool 實例。
        """
        description = (
            """
                當使用者上傳的文件的副檔名為'cpp', 'go', 'java', 'kt', 'js', 'ts', 'php', 'proto', 'py', 'rst', 'rb' ,'rs', 'scala' ,'swift',
                'tex', 'html', 'sol', 'cs', 'cbl', 'c', 'lua', 'pl', 'hs', 'ex'時，必須使用這個工具
                這個工具可以從本地的程式碼文件中檢索與使用者的問題或查詢最相關的資訊。
                使用者提供程式碼文件的路徑，以及希望查詢的問題或內容，工具會返回與之相關的結果。
            """
        )
        
        return StructuredTool.from_function(
            func=self.create_retriever,
            name="retriever_for_code_files",
            description=description,
            args_schema=self.CodeInput,
            handle_tool_error=self.handle_tool_error
        )

    def handle_tool_error(self, error):
        """
        處理工具使用過程中出現的錯誤。

        Args:
            error: 錯誤對象。

        Returns:
            格式化的錯誤訊息。
        """
        return f"在使用工具時遇到了問題：{str(error)}。可能是由於使用者提供了錯誤的路徑等因素造成的"
