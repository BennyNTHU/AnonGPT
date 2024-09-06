from langchain.text_splitter import HTMLHeaderTextSplitter, Language, MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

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

print(file_extension_mapping['py'])

code_splitter = RecursiveCharacterTextSplitter.from_language(
    language=file_extension_mapping['py']
)