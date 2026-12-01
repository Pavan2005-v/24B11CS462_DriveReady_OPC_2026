# Sweet Crumbs – Order Approval System

A command-line bakery order assistant built with **LangChain**, **LangGraph**, **Groq**, and **Pydantic**.

The application reads a customer's natural-language order, extracts and validates the order details, calculates the price, and pauses for the bakery owner's approval. An approved order is appended to a CSV file; a rejected order is not saved.

## Features

- **Natural-language order extraction:** Converts a customer's message into structured order details.
- **Input validation:** Uses a Pydantic model to validate the menu item and quantity.
- **Automatic price calculation:** Calculates the total using the bakery menu.
- **Human-in-the-loop approval:** Pauses the workflow and asks the owner to approve or reject the order.
- **Conditional workflow:** Routes approved orders to the operations step and rejected orders to a decline response.
- **CSV storage:** Saves approved orders in `data/orders.csv`.
- **Automated scenarios:** Includes tests for approval, rejection, invalid menu items, and safe placement of side effects.

## Tech Stack

- Python
- LangChain
- LangChain-Groq (`ChatGroq`)
- LangGraph
- Pydantic
- python-dotenv
- CSV (Python standard library)

## Project Structure

```text
Day-7/
├── app.py              # Command-line application
├── graph.py            # LangGraph workflow, state, nodes, and routing
├── tools.py            # Groq model setup, menu, and CSV-saving function
├── test_graph.py       # Automated workflow tests
├── requirements.txt    # Python dependencies
├── data/
│   └── orders.csv      # Approved orders
├── .env                # Local API key (create this yourself)
└── .gitignore
```

> The `.venv/` directory is a local virtual environment and is not required in the repository. Do not commit `.env` or expose your API key.

## How the Workflow Works

The LangGraph workflow contains four nodes:

1. **Sales**
   - Sends the customer's message to the language model.
   - Extracts the customer's name, menu item, quantity, pickup date, and eggless preference.
   - Validates the extracted data with the `Order` Pydantic model.
   - Calculates the total using the menu price.

2. **Owner Approval**
   - Uses LangGraph's `interrupt()` to pause execution.
   - Presents the extracted order and total for the owner to review.
   - Waits for a `yes` or `no` response.

3. **Operations**
   - Runs only when the owner approves the order.
   - Appends the approved order to `data/orders.csv`.
   - Prepares a confirmation message for the customer.

4. **Decline**
   - Runs when the owner rejects the order.
   - Returns a polite message without saving the order.

### Workflow Diagram

```text
START
  |
  v
Sales (extract, validate, calculate total)
  |
  v
Owner Approval (interrupt and wait)
  |
  +---- yes ----> Operations (save order and confirm) ----> END
  |
  +---- no -----> Decline (do not save) ------------------> END
```

Each customer interaction in `app.py` gets a new thread ID. The graph uses an in-memory checkpointer to resume the paused approval flow during that process.

## Bakery Menu

| Item | Price |
|---|---:|
| Plum cake | ₹500 |
| Chocolate cake | ₹650 |
| Cupcake | ₹80 |

The total is calculated as:

```text
Total = Item price × Quantity
```

## Setup

### 1. Clone or download the project

Open a terminal in the `Day-7` project directory.

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the Groq API key

Create a `.env` file in the project root (`Day-7/`) and add:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Replace the placeholder with your own Groq API key. Keep this file private and do not commit it to Git.

## Run the Application

From the `Day-7` directory, run:

```bash
python app.py
```

Enter an order when prompted. The application will display the extracted order and ask the owner for approval.

Example customer message:

```text
Hi, I'm Ravi. I need 2 eggless plum cakes for 24 Dec.
```

Example approval prompt:

```text
OWNER – Approve? Ravi · 2 × plum cake · 24 Dec · eggless=True · Rs 1000
yes / no:
```

Enter `yes` to save and confirm the order, or `no` to decline it. Type `quit`, `exit`, or `q` to close the application.

## Run the Tests

From the `Day-7` directory:

```bash
python test_graph.py
```

The test script covers these scenarios:

| Test | Expected behaviour |
|---|---|
| YES path | Order is confirmed and one new row is appended to the CSV |
| NO path | Order is declined and the CSV remains unchanged |
| Invalid item | An item outside the defined menu is rejected before owner approval |
| Break-on-purpose demonstration | Explains why saving an order before the approval interrupt can cause an incorrect or duplicate write |

The tests invoke the language model, so a valid Groq API key and an internet connection are required. The YES-path test writes to `data/orders.csv`; run tests with test data in mind.

## Data Storage

Approved orders are stored in `data/orders.csv` with the following columns:

| Column | Description |
|---|---|
| `name` | Customer's first name |
| `item` | Ordered menu item |
| `qty` | Quantity |
| `date` | Pickup date as extracted from the message |
| `eggless` | Whether an eggless order was requested |
| `total` | Calculated order total in rupees |

Rejected orders are not appended to the CSV.

## Important Implementation Detail

The `save_order()` function is deliberately called in the **Operations** node, after the owner-approval interrupt. It should not be placed before `interrupt()` in the approval node. When a paused LangGraph node resumes, that node may execute again from its beginning; placing a CSV write before the interrupt can therefore write an order before approval and cause another write on resume.

## Notes

- The menu and prices are currently hard-coded in `tools.py`.
- The pickup date is stored as text; the project does not currently perform date parsing or date validation.
- The graph uses `InMemorySaver`, so checkpoint state is held in memory rather than persisted across application restarts.
- The application is a command-line demonstration, not a deployed ordering service.
