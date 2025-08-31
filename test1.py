from app.services.llm_interface import answer_question

sample_transactions = [
    {"date": "2024-01-10", "description": "Salary Credit", "amount": 50000, "balance": 50000},
    {"date": "2024-01-12", "description": "Grocery Store", "amount": -4500, "balance": 45500},
    {"date": "2024-01-14", "description": "Netflix", "amount": -800, "balance": 44700}
]

question = "How much did I spend on entertainment?"

response = answer_question(sample_transactions, question)
print("LLM Response:\n", response)
