import sys
from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate

# 1. Connect LangChain to your local Ollama model
import os
ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
llm = OllamaLLM(model="qwen2.5-coder:1.5b", base_url=ollama_host)

# 2. Define prompt instructions for SQL generation
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert SQL assistant. Convert the user's request into a valid PostgreSQL query. Return ONLY the raw SQL code without formatting or markdown."),
    ("user", "{question}")
])

# 3. Create the execution chain
chain = prompt | llm

def main():
    print("=" * 60)
    print("Phase 1: Local Text-to-SQL Generator (Interactive Test Shell)")
    print("Type your request below. Type 'exit' or 'quit' to stop.")
    print("=" * 60 + "\n")

    while True:
        try:
            user_question = input("\nEnter prompt > ").strip()

            if not user_question:
                continue

            if user_question.lower() in ["exit", "quit"]:
                print("Exiting interactive test shell.")
                sys.exit(0)

            print(f"\nProcessing request: '{user_question}'")
            print("Generating SQL Query...\n")

            response = chain.invoke({"question": user_question})

            print("--- Generated Output ---")
            print(response)
            print("------------------------")

        except KeyboardInterrupt:
            print("\nExiting interactive test shell.")
            sys.exit(0)

if __name__ == "__main__":
    main()
    