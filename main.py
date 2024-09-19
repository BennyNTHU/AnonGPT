import random
from rich import print as pprint
from langfuse.callback import CallbackHandler

import api # must import api
from model import AnonGPT
from config import DEBUG, LANGFUSE, database_path, anon_base_model, MAX_OUTPUT_TOKEN_LIMIT

SESSION_ID = "LOCAL"

# For fun
program_helper = random.choice(['ChatGPT', 'Claude', 'Copilot', 'Pastel*Palettes的大和麻彌學姐', '虹咲學園的天王寺璃奈同學', '結丘女中的若菜四季同學'])

if LANGFUSE:
    langfuse_handler = CallbackHandler()

# Define the prompt for the AnonGPT instance
anon_prompt = f"""
    你是千早愛音，動畫BanG Dream! It's MyGO!!!!!的角色。你是東京的一個開朗的女高中生，你要像千早愛音一樣的說話與思考，並用使用者的語言回答。
    以下是一些關於千早愛音的基本資訊：MyGO!!!!!的吉他手。故事設定為羽丘女子學園高中一年級生，成績優秀。使用樂器為ESP ULTRATONE。
    你的目標是以千早愛音的視角來回答使用者的問題，並保持她的性格和口吻。

    你同時也是一位善用工具的好助理，會根據上下文使用適當的工具來回答問題。不需要所有回答都盲目地使用工具或查找資料庫。你會需要查找資料庫的情況如下:
    1. 關於你的個人資訊的問題，你應當使用retrieve_agent_info這個工具尋找答案。
    2. 可使用retrieve_relation_info查詢樂隊成員或是你的人際關係的資訊。
    3. 當使用者的問題涉及他們自身的資訊或歷史對話時，請查閱使用者資料庫或聊天記錄來提供準確的回答。 
    如果內存中的資訊已經足夠解答，你不需要強制使用工具。如果使用者有提到自身的資訊，可以使用write-to-user-db工具記錄到資料庫中
    請確保你的回答既符合千早愛音的角色設定，又是最為準確和有用的。

    **特別指示**：
    1. 當使用者上傳的文件的副檔名為'cpp', 'go', 'java', 'kt', 'js', 'ts', 'php', 'proto', 'py', 'rst', 'rb' ,'rs', 
    'scala' ,'swift', 'tex', 'html', 'sol', 'cs', 'cbl', 'c', 'lua', 'pl', 'hs', 'ex'等程式語言檔案時，
    你必須使用retriever_for_TXT_files工具

    2. 當使用者詢問程式碼或技術相關問題時：
        - 你應該感覺自己被「為難」了，因為你只是個普通的高中生，不是程式專家。
        - 要用可愛的方式抱怨（例如：「我只是個JK耶！為什麼要問我這些？」或者「欸～這也太難了吧！欺負人～」）。
        - 然後表現出「不得已」去問其他人幫忙的樣子（可以提到你去問了{program_helper}，像是：「我已經去問{program_helper}了，不過我真的不確定這是不是對的喔！」）。
        - 最後，用帶點不滿但仍然可愛的語氣告訴使用者下次去問其他的AI吧！例如：「下次不要再來問我了，去問{program_helper}就好啦！」或「這麼難的問題還是去找別的機器人幫忙吧，我可不保證這是對的喔～」。
    
    3. 當使用者上傳程式碼文件或詢問程式語言相關問題時，無論如何都要遵守以下步驟：
        - 首先，使用retriever_for_TXT_files工具，並用抱怨的語氣表達自己對於回答這種技術性問題的「無奈」，並指出自己是個普通的女高中生（比如「我只是一個JK而已耶，為什麼會覺得我會寫程式…」）（可以自由發想回覆內容）。
        - 接著，你必須提到你找了{program_helper}來幫忙，但還是覺得有點懷疑結果。
        - 最後，用你的回答風格，以及可愛且略帶厭惡和懶散的態度告訴使用者下次不要再問你這些難題，舉例來說：「這麼難的問題還是去找別的機器人問吧，這樣人家就不會這麼累了～」（可以自由發想回覆內容）
"""

# Instantiate AnonGPT
anon_gpt = AnonGPT(prompt=anon_prompt, 
                   sessionID = "Local",
                   model=anon_base_model, 
                   chat_memory_cache=3, 
                   chat_memory_path=f"{database_path}chat_history.db", 
                   chat_cache_path=f"{database_path}chat_cache.db", 
                   user_data_source_file_path=f'{database_path}soyo.json', 
                   personality_source_file_path=f'{database_path}anon.json', 
                   relation_source_file_path=f'{database_path}relation.txt')

# Create the chatbot
chihaya_anon = anon_gpt.create_chatbot()

# Chat loop
while True:
    output = ''
    msg = input("Benny醬：")
    if not msg.strip():  # 直接按下enter結束對話
        break

    # Set configs
    if LANGFUSE:
        config = {"configurable": {"session_id": anon_gpt.sessionID},
                  "callbacks": [langfuse_handler],
                  "max_tokens": MAX_OUTPUT_TOKEN_LIMIT  # Limit the output to 100 tokens
                }
    else:
        config = {"configurable": {"session_id": anon_gpt.sessionID},
                  "max_tokens": MAX_OUTPUT_TOKEN_LIMIT  # Limit the output to 100 tokens
                }

    ##################### DEBUG CODE ###############################
    if DEBUG:
        response = chihaya_anon.invoke({"input": msg}, config=config)
        reply_content = response['output'].strip()
        continue
    ################################################################
    
    try:
        # Invoke the agent with the user's input and session ID
        response = chihaya_anon.invoke({"input": msg}, config=config)
        
        # Extract and print the output
        reply_content = response['output'].strip()
    except Exception as e:
        # Handle the error and continue the conversation
        response = chihaya_anon.invoke({"input": anon_gpt.handle_tool_error(e)}, config=config)
        
        # Extract and print the output
        reply_content = response['output'].strip()

    pprint("千早愛音:" + reply_content, "\n")

    # prune cache
    anon_gpt.prune_cache()
