from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate

# 1. Connect LangChain to your local Ollama model
llm = Ollama(model="qwen2.5-coder:1.5b")

# 2. Define prompt instructions for SQL generation
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert SQL assistant. Convert the user's request into a valid PostgreSQL query. Return ONLY the raw SQL code without formatting or markdown."),
    ("user", "{question}")
])

# 3. Create the execution chain
chain = prompt | llm

# 4. Run a test prompt
user_question = "Find the top 5 customers who spent the most money in 2024"
print(f"User Request: {user_question}\n")

response = chain.invoke({"question": user_question})
print("Generated SQL Query:")
print(response)