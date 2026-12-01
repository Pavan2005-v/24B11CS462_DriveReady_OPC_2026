import csv
import os
from dotenv import load_dotenv, find_dotenv
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(), override=True)   # reads GROQ_API_KEY from .env

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

MENU = {
    "plum cake":       500,
    "chocolate cake":  650,
    "cupcake":          80,
}

def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved order to the CSV orders file."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["name", "item", "qty", "date", "eggless", "total"]
        )
        if is_new:
            writer.writeheader()
        writer.writerow(order)
