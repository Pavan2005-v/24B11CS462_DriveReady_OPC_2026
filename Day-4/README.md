# CampusBite: AI-Powered Campus Cafeteria Assistant — Day 4

Day 4 focuses on order handling and validation.

## Files
- `day4.ipynb`: notebook with LangChain/Groq setup, menu and policies, chatbot prompt, helper functions for quantity validation and saving confirmed orders, and a conversational loop.
- `test.csv`: eight behavioral test scenarios supplied for Day 4.

## Features in this prototype
- Menu-price lookup using a supplied menu.
- Prompts to collect customer name and service type in the sample guided-order helper.
- Rejects zero or negative quantities in the helper.
- Requires an explicit confirmation flag before the helper saves an order.
- Saves confirmed sample orders locally in `orders.csv`.
- Includes test scenarios for ambiguous sandwiches and unavailable items.

## Sample menu (INR)
Chicken biryani ₹120; veg biryani ₹90; masala dosa ₹50; idli ₹30; samosa ₹20; veg burger ₹70; chicken burger ₹100; veg sandwich ₹60; chicken sandwich ₹80; tea ₹15; coffee ₹25; fresh lime juice ₹40.

## Sample cafeteria policy
8 AM–8 PM, Monday through Saturday; closed Sundays. Takeaway is available. Delivery minimum ₹100 with a ₹10 fee. These are prototype assumptions and should be verified before deployment.

## Requirements
- Python 3
- Google Colab or Jupyter Notebook
- Groq API key

## Setup and run
1. Open `day4.ipynb` in Google Colab or Jupyter.
2. Run the installation cell.
3. Run the API setup cell and enter your Groq API key securely.
4. Run the notebook cells in order.
5. To evaluate, upload `test.csv` and run `run_tests("test.csv")`.

## Testing
The test runner sends each customer message to the model and checks for a simple keyword. It prints `PASS` only for keyword matches and `REVIEW` otherwise. Keyword checks are not robust behavioral evaluations; review the responses against the expected behavior column. The helper `order_demo(...)` is a separate deterministic demonstration of validation and saving, not a full integration with the LLM conversation state.

## Saving an order
The helper `order_demo(name, item, quantity, service, confirmed=True)` writes confirmed order records to a local `orders.csv`. This is a demonstration only. It does not send orders to cafeteria staff, a point-of-sale system, or a delivery service. The interactive LLM loop does not automatically invoke this helper or save orders.

## Security and limitations
- Never commit or share your API key.
- Menu and policy data are sample values.
- No payment, POS, inventory, or real fulfilment integration.
- `orders.csv` is a local demonstration record; it is not a live order system.

## Next steps
Implement explicit stateful order collection, multi-item carts, confirmation tied to the conversation, database persistence, UI, and stronger unit tests.
