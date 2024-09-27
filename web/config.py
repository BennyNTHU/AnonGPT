import json

def get_config():
    with open('web_settings.json', 'r', encoding='utf-8') as file:
        return json.load(file)