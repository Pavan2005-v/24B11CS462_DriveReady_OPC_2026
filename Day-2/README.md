# CampusConnect — Day 2 Agentic AI Project

## Overview

CampusConnect is a command-line campus event registration assistant built with the Groq API and Python function calling.

It helps students explore a predefined list of campus events, calculate registration fees, and manage a temporary registration cart. This is a demonstration project: it does **not** connect to a real university event portal or complete official registrations.

## Features

- Lists and discusses events and their fees.
- Calculates the fee for a requested event and quantity.
- Adds event registrations to a cart.
- Removes events from the cart.
- Updates registration quantities.
- Displays the cart and calculates the total.
- Maintains a short conversation history.
- Uses tool/function calling to let the model invoke Python functions.
- Logs function calls for visibility.
- Handles Groq rate-limit and connection errors.

## Sample events

| Event | Fee |
|---|---:|
| AI Workshop | ₹250 |
| Web Development Bootcamp | ₹300 |
| Cybersecurity Seminar | ₹150 |
| Cloud Computing Workshop | ₹250 |
| Coding Contest | ₹100 |
| Robotics Exhibition | ₹120 |
| Startup Networking Session | ₹200 |
| Data Science Webinar | ₹80 |

These are sample values defined in the notebook, not official university event listings or prices.

## Technologies

- Python
- Groq Python SDK
- Groq chat completions API
- LLM tool/function calling
- JSON
- Jupyter Notebook / Google Colab

## Requirements

- Python 3.9+
- A Groq API key
- Internet connection
- Jupyter Notebook, JupyterLab, or Google Colab

## Run in Google Colab

1. Upload `CampusConnect_Event_Registration_Day2.ipynb` to Google Colab.
2. Run the first cell to install the Groq SDK.
3. Run the second cell.
4. When prompted, enter your Groq API key. The input is hidden.
5. Chat with CampusConnect in the input prompt.

## Run locally

1. Download the notebook.
2. Install Jupyter if it is not already installed:

   ```bash
   python -m pip install notebook
   ```

3. Start Jupyter:

   ```bash
   jupyter notebook
   ```

4. Open `CampusConnect_Event_Registration_Day2.ipynb`.
5. Run the cells from top to bottom and enter your Groq API key when prompted.

Install the SDK manually if needed:

```bash
python -m pip install groq
```

## Example prompts

- `Show me the available events.`
- `What is the fee for two AI workshop registrations?`
- `Add two coding contest registrations.`
- `Add one robotics exhibition registration.`
- `Show my cart.`
- `Update the AI workshop quantity to 3.`
- `Remove the coding contest from my cart.`
- `Calculate my total fee.`

## Important implementation notes

- The notebook uses the model ID `openai/gpt-oss-120b`. Model availability can change; if Groq reports that this model is unavailable, select a currently supported model in your Groq account and update the `MODEL` variable.
- The cart is stored in Python memory. It is cleared when the notebook runtime/kernel restarts.
- The event list and fees are hardcoded sample data.
- The assistant only prepares a cart and fee estimate. It does not reserve seats, collect payments, or submit an official registration.
- Tool calling is controlled by the model. For production use, add stricter validation and explicit user confirmation before any real-world action.

## Security

- Never commit your Groq API key to GitHub.
- Do not paste API keys into notebook source code.
- The notebook uses `getpass()` so the key is not echoed in the output.
- If you later move the key to a `.env` file, add `.env` to `.gitignore`.
- Never share passwords, OTPs, or recovery codes with the assistant.

## Files

- `CampusConnect_Event_Registration_Day2.ipynb` — runnable notebook.
- `README_CampusConnect_Event_Registration_Day2.md` — project documentation.
