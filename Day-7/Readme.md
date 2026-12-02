### [DAY 7] Human-in-the-Loop Approval Workflow with LangGraph

- **Project Files:** `Day7/`
  - [`app.py`](app.py) – Interactive CLI approval loop for CampusBite Bot
  - [`graph.py`](graph.py) – Four-node LangGraph StateGraph (`sales`, `owner_approval`, `operations`, `decline`) and Pydantic `Order` schema
  - [`tools.py`](tools.py) – Groq LLM initialization, CampusBite `MENU`, delivery policy helpers, and `save_order()` CSV persistence
  - [`test_graph.py`](test_graph.py) – Automated test suite for YES, NO, invalid item, invalid quantity, sub-minimum delivery, and interrupt safety
  - [`requirements.txt`](requirements.txt) – Python dependencies
  - [`data/orders.csv`](data/orders.csv) – Local CSV order storage
- **Domain:** CampusBite Bot (Campus Cafeteria Order Approval System — continuing Days 3–6)
- **Concepts & Implementation:**
  - **LangGraph StateGraph:** Built a four-node workflow (`sales` → `owner_approval` → `operations` / `decline`) with an `InMemorySaver` checkpointer to manage campus cafeteria order processing.
  - **Structured Output with Pydantic:** Extracted and validated student/customer order details (`name`, `items`, `quantities`, required `order_type` (`dine-in`, `takeaway`, `delivery`), optional `address` for delivery orders, optional `date`, and calculated `total`).
  - **Sales Node:** Validated ordered items against the CampusBite menu, enforced quantities ≥ 1, enforced the ₹100 minimum subtotal for campus delivery, and calculated the order total automatically in INR (including the ₹10 delivery fee when `order_type` is `delivery`).
  - **Human-in-the-Loop (HITL):** Paused workflow execution at `owner_approval` so the cafeteria owner/staff can review the order summary before any order is saved.
  - **Interrupt & Resume:** Used LangGraph `interrupt()` and `Command(resume=answer)` to pause and resume execution per unique `thread_id`.
  - **Conditional Routing:** Directed approved orders (`yes` / `y`) to the `operations` node and rejected orders (`no`) to the `decline` node.
  - **Operations & Decline Nodes:** `operations` saves approved orders to `data/orders.csv` and confirms with the student; `decline` returns a polite rejection message without saving.
  - **CSV Order Management:** Stored approved orders (`name`, `items`, `quantities`, `order_type`, `address`, `date`, `total`) in `data/orders.csv` with automatic header creation.
  - **Automated Testing:** Tested YES approval, NO rejection, invalid menu item rejection, invalid quantity rejection, delivery minimum enforcement, and the break-on-purpose explanation using an isolated temporary CSV file.

- **CampusBite Menu (INR):**
  - `chicken biryani` – ₹120
  - `veg biryani` – ₹90
  - `masala dosa` – ₹50
  - `idli` – ₹30
  - `samosa` – ₹20
  - `veg burger` – ₹70
  - `chicken burger` – ₹100
  - `veg sandwich` – ₹60
  - `chicken sandwich` – ₹80
  - `tea` – ₹15
  - `coffee` – ₹25
  - `fresh lime juice` – ₹40

- **Cafeteria Policies:**
  - Opening hours: 8 AM–8 PM, Monday through Saturday (closed Sundays)
  - Order types: `dine-in`, `takeaway`, `delivery`
  - Delivery: minimum subtotal of ₹100 and ₹10 delivery fee

- **Run Locally:**
  1. Install dependencies: `pip install -r requirements.txt`
  2. Set `GROQ_API_KEY` in a `.env` file (or environment variable).
  3. Run the interactive approval CLI from `Day7/`: `python app.py`
  4. Run automated tests from `Day7/`: `python test_graph.py`

- **Tech Stack:** Python, LangChain, LangGraph, Groq API (`langchain-groq`), Pydantic, CSV, python-dotenv.
