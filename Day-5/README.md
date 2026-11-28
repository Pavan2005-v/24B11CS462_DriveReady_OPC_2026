# CampusBite Day 5 — RAG + Conversation Memory

## Goal
Add retrieval-augmented generation (RAG) and thread-based conversation memory to the CampusBite cafeteria assistant.

## What this notebook covers
- Sentence Transformers (`all-MiniLM-L6-v2`) embeddings for cafeteria facts
- FAISS vector index for similarity-based retrieval
- `search_faq` tool to retrieve relevant cafeteria knowledge
- LangGraph `InMemorySaver` checkpointing for conversation memory by thread ID
- Agent connected to `get_price`, `check_availability`, `log_order`, and `search_faq`
- Demonstrations of memory, retrieval questions, and interactive chat

## Run in Google Colab
1. Upload `day5.ipynb` to Google Colab.
2. Run cells in order.
3. Enter your Groq API key when prompted.
4. Allow dependencies to install and the embedding model to download.
5. Test the memory and FAQ demonstrations.
6. Use the interactive cell; type `exit` to stop.

## Sample data
The prototype uses a sample menu and policy dataset in the notebook. The data includes sample prices in INR, opening hours, takeaway and delivery policy. Update the `MENU`, `AVAILABILITY`, and `FACTS` lists to reflect actual cafeteria information.

## Notes and limitations
- `InMemorySaver` stores memory only for the current runtime session; it is not persistent across restarts.
- FAISS retrieval only searches the facts included in `FACTS`.
- Orders are written to a local `orders.csv` prototype and are not a real payment or order-management system.
- The model may occasionally respond incorrectly; evaluate outputs and use a production-grade validation and backend before deployment.
- Never expose API keys in notebook outputs or public repositories.

## Day 5 concepts
**RAG:** Convert knowledge into embeddings, retrieve semantically relevant facts, and provide those facts to the agent through a tool.

**Conversation memory:** Use thread IDs with a checkpoint saver to retain context across multiple turns in a single thread.
