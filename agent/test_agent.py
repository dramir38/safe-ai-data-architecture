import sys
from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate


# THESE WILL BE DELETED AND LOGIC WILL ONLY HAPPEN IN THE PROXY
from sql_validator import SQLValidator
validator = SQLValidator()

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


# THIS NEEDS TO BE A FUNCTION THAT CAN BE CALLED IN THE AI.PY FILE AND RETURNS GENERATED SQL AT THE END OF THE FUNCTION


def main():
    print("=" * 60)
    print("Phase 1: Local Text-to-SQL with Security Validation (Interactive Test Shell)")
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

            response = chain.invoke({"question": user_question}).strip()

            # Remove Markdown code fences if the model ignores instructions
            generated_sql = response

            if generated_sql.startswith("```"):
                lines = generated_sql.splitlines()

                if lines and lines[0].startswith("```"):
                    lines = lines[1:]

                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]

                generated_sql = "\n".join(lines).strip()

            print("--- Generated SQL ---")
            print(generated_sql)
            print("---------------------")

            # Send generated SQL through security controls THIS CAN BE MOVED TO MAIN BACKEND LOGIC
            validation = validator.validate(generated_sql)

            print("\n--- Security Validation ---")

            if validation.allowed:
                print("ALLOWED")
            else:
                print("BLOCKED")

            print("Reason:", validation.reason)

            if validation.tables:
                print("Tables:", validation.tables)

            if validation.columns:
                print("Columns:", validation.columns)

            print("---------------------------")

        except KeyboardInterrupt:
            print("\nExiting interactive test shell.")
            sys.exit(0)

if __name__ == "__main__":
    main()
    