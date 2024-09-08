# AnonGPT Development Issues

## 一. 重要issues (依序處理):
1. 前端頁面需要統整喜歡或不喜歡給後端進行儲存
2. 使用`langchain_experimental.graph_transformers.llm.LLMGraphTransformer`從樂隊關係資料庫中以自然語言增加Knowledge Graph。存取到Neo4j後給模型回答問題
3. 廣泛蒐集愛音的資料以及MyGO!!!!!相關劇情(包含手遊以及動畫劇情，越詳細越好)

## 二. 未來希望能新增的feature
1. 將LLM輸出與text to speech模型結合
2. 與Live2D做結合(由LLM自行決定動作與表情)
3. 根據MyGO!!!!!的台詞和手機遊戲台詞做QLora微調
4. 使用Textgrade對prompt和description做優化
5. 支援其他公司的LLM，如Claude，Gemini，LLaMa3等等大語言模型。[ref](https://python.langchain.com/v0.2/docs/integrations/llms/)

## 三. 前後端結合
1. GCP（Google雲端）（開發中）
2. Microsoft Azure（開發中）
3. Discord聊天機器人（開發中）
4. Line聊天機器人（開發中）

## 四. 未來研究方向(依優先順序)
1. 使用fast api deploy到sever base並開雲端VM
2. 研究text to speech技術
3. 研究LLM的微調
4. 研究graphRAG
5. 研究Cognitive architecture agent (有概念就好，這還很新，未必是未來的主流)