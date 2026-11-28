# CampusBite: AI-Powered Campus Cafeteria Assistant

## Day 3

CampusBite is a conversational AI assistant prototype for a campus cafeteria. It uses LangChain and Groq to answer menu questions, provide cafeteria information, and help students discuss orders in natural language.

### Day 3 features
- Conversational question-and-answer flow using a Groq-hosted language model.
- Menu and price information supplied in the system prompt.
- Conversation history for follow-up questions.
- Cafeteria policy information: hours, takeaway, delivery minimum and charge.
- CSV keyword-based testing.

### Project files
- `day3.ipynb` — notebook with setup, chatbot, prompt, conversation loop, and test runner.
- `test.csv` — sample test questions and expected keywords.

### Menu used in the prototype
| Item | Price (INR) |
|---|---:|
| Chicken biryani | ₹120 |
| Veg biryani | ₹90 |
| Paneer fried rice | ₹100 |
| Egg fried rice | ₹90 |
| Veg fried rice | ₹80 |
| Masala dosa | ₹50 |
| Idli | ₹30 |
| Samosa | ₹20 |
| Chicken sandwich | ₹80 |
| Veg sandwich | ₹60 |
| Tea | ₹15 |
| Coffee | ₹25 |
| Fresh lime juice | ₹40 |

Prototype policies: Open 8 AM–8 PM Monday–Saturday; closed Sunday; takeaway available; campus delivery for orders of ₹100 or more; delivery charge ₹10. These are example data and should be verified with the actual cafeteria before deployment.

## Requirements
- Python 3
- Jupyter Notebook or Google Colab
- Groq API key

## Installation
Run in a notebook cell:

```bash
pip install -q langchain langchain-groq pandas
```

## Configuration
1. Obtain a Groq API key from the Groq developer platform.
2. Run the notebook's API configuration cell.
3. Enter the key when prompted. The notebook uses `getpass` so the key is not echoed.
4. Run notebook cells in order.

Do not commit, publish, or share API keys.

## Run the chatbot
Run the chatbot loop cell. Ask questions such as:
- Show me the menu.
- What is the price of idli?
- Are you open on Sundays?
- Can I order takeaway?

Enter `bye`, `exit`, or `quit` to stop the loop.

## Run tests
Place `test.csv` in the notebook's working directory, then run:

```python
run_tests("test.csv")
```

Each test sends a question to the chain with empty history and checks whether the response contains the `must_include` keyword. This is a basic test method and may fail when the model uses different wording, punctuation, or formatting. A passing keyword test does not guarantee the answer is factually correct.

## Limitations
- This prototype is not connected to a live menu, POS, inventory, payments, or delivery system.
- Menu and policy details are sample values.
- Keyword-based testing is approximate.
- The chatbot should not promise order placement or fulfillment unless integrated with a real ordering backend.

## Next steps
- Implement cart state and deterministic price calculations.
- Validate menu and policy answers against structured data.
- Add a web app interface (e.g., Streamlit).
- Integrate cafeteria inventory, orders, and payment systems.
- Add stronger automated tests and multilingual test cases.

---
Built as a Day 3 prototype for **CampusBite: AI-Powered Campus Cafeteria Assistant**.
