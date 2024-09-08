# AnonGPT 技術與配置文件

## 一. 程式碼配置

1. `config.py`: 定義全域變數，包括所使用的文本嵌入模型與 LLM。
2. `db.py`: 用於建構角色設定的資料庫，並定義了調用與寫入資料庫的工具。其中調用了`config.py`。
3. `tool.py`: 定義聊天機器人所能使用的工具以及錯誤處理函式，其中調用了`config.py`。
4. `model.py`: 實作聊天機器人類別，其中調用了`config.py`、`db.py`與`tool.py`。
5. `main.py`: 本地端運行的使用者介面，其中調用了`api.py`、`model.py`與`config.py`。程式使用方法如下：
   - Windows: 使用 VS Code `Run` > `Run without debugging`
   - Linux: 使用指令 `python main.py`
6. `frontend.py`: 以gradio實作之網頁前端
7. `api.py`: API 設定。由於本程式碼包含作者的 API 金鑰，因此不會推送至 GitHub。使用者需自行新增該檔案或配置自己的環境變數。內容如下：

```python
import os 

os.environ['OPENAI_API_KEY'] = "your-api-key"
os.environ['GOOGLE_JSON_API'] = "your-api-key"
os.environ['GOOGLE_SEARCH_ENGINE_ID'] = "your-api-key"
os.environ['LANGFUSE_PUBLIC_KEY'] = "your-api-key"
os.environ['LANGFUSE_SECRET_KEY'] = "your-api-key"
os.environ['LANGCHAIN_API_KEY'] = "your-api-key"
```

## 二. 文件配置:

agent/  聊天機器人的資料夾，不會推送到雲端
│  
├── agent_output/  
│   └──  聊天機器人的輸出文件（如圖片、未來可能會有的程式碼等）  
├── database/  
│   ├── agent_db/  
│   │   └──  由 agent 讀取 `anon.json` 後生成的資料庫，內容是愛音的個性以及過去經歷（即愛音視角下 MyGO!!!!! 動畫劇情）  
│   ├── user_db/  
│   │   └──  由 agent 讀取 `soyo.json` 後生成的資料庫，內容是使用者相關資訊，愛音能在對話時記錄使用者所提到的經歷或特徵等  
│   ├── relation_db/  
│   │   └──  由 agent 讀取 `relation.txt` 後生成的資料庫，內容是愛音與 MyGO!!!!! 其他角色之間的關係，以及愛音對他們的認知  
│   ├── chat_cache.db  
│   │   └──  由 `FAISS` 資料庫建構的對話紀錄，為快取記憶，愛音每次對話都會讀取此資料庫中的對話紀錄，預設為6筆  
│   └── chat_history.db  
│       └──  由 `FAISS` 資料庫建構的完整對話紀錄  
├── user_upload/  
│   └──  使用者上傳的檔案將存放於此處供愛音讀取。只有在使用`main.py`在terminal運行時才會使用
└── processing/  
    └──  愛音處理使用者上傳的檔案時，將依據讀取的檔案建構`Chroma`資料庫，並在查詢資料庫後統整回傳，每次重起對話窗口時會重置

dev/  
└──  存放開發使用的 Notebook，不會推送至 GitHub

docs/  
└──  存放技術文件與開發文件

env/  
└──  存放Dockerfile以及conda環境的`.yml`檔案

media/  
└──  存放前端網頁以及`README.md`中的多媒體檔案

## 三. 環境配置

### 1. 使用Docker

使用指令

`sudo docker build -t openai .`

建立Docker容器後，利用

`docker run -it --rm -p 8000:8000 openai`

進入容器，並輸入

`conda activate openai`

後，使用

`python main.py`

即可與愛音對話

### 2. 使用conda

使用指令

`conda env create -f environment.yml`

創建環境，接著輸入

`conda activate openai`

後，使用

`python main.py`

即可實現本地端與愛音對話，或是使用

`python frontend.py`

後點選terminal上的連結，即可在前端網頁中與愛音對話

## 四. 開發的注意事項
1. 可以從LangSmith或Langfuse上追蹤每次request花了多少錢
2. 愛音會綁定三個database:一個是人格資料庫，一個是人際關係資料庫，一個是使用者資料庫。必要的時候愛音會參考這些資料庫來回答問題
3. 可閱讀技術文件`documents.md`
4. 對於聊天紀錄，愛音只會讀取cache，至於其他在memory中的聊天紀錄則是給使用者查閱或展現在前端上的，與模型無關