# Day 6 – CampusBite: Multi-Agent Cafeteria Assistant

## Overview

Day 6 continues the **same CampusBite cafeteria assistant** developed in Days 3–5. The focus is to make the assistant more organized by adding intent classification and routing messages to specialized agents.

Rather than using one agent for every request, the workflow first classifies the student's message and then sends it to the right handler.

## Day 6 objective

Build a LangGraph workflow that classifies incoming messages into three categories:

| Intent | Meaning | Handler |
|---|---|---|
| `faq` | Questions about menu, prices, availability, timings or cafeteria policies | CampusBite FAQ agent |
| `order` | Student wants to place a food order | CampusBite order agent |
| `other` | Greetings or unrelated messages | General response node |

## How Day 6 extends Days 3–5

- **Day 3 – Conversational CampusBite:** Students can ask about the cafeteria menu, prices, timings and policies.
- **Day 4 – Order Management:** Adds order details, validation, confirmation and local order recording.
- **Day 5 – RAG and Conversation Memory:** Adds semantic FAQ retrieval, tools and conversation memory.
- **Day 6 – Multi-Agent Routing:** Adds an intent classifier and two focused agents so FAQ questions and order requests follow different paths.

The business problem remains the same throughout: **help students get cafeteria information and place food orders through one AI assistant.**

## Workflow

```text
Student message
      |
      v
Intent classifier
      |
      +---- faq ----> FAQ agent
      |                 |
      |                 +--> search_faq
      |                 +--> get_price
      |                 +--> check_availability
      |
      +---- order --> Order agent
      |                 |
      |                 +--> get_price
      |                 +--> check_availability
      |                 +--> log_order (after confirmation)
      |
      +---- other --> Greeting / general response
                        |
                        v
                       END
```

## Technologies used

- Python
- LangChain agents
- LangGraph `StateGraph`
- Pydantic structured output
- Existing Day 5 CampusBite tools and knowledge base

## Prerequisites

This notebook is intended to be run **after the Day 5 CampusBite setup** in the same Python/Jupyter session. It expects these objects to be defined:

- `llm`
- `search_faq`
- `get_price`
- `check_availability`
- `log_order`

Run the Day 5 cells that configure the model and tools before running `day6_campusbite.ipynb`. The notebook checks for these resources and reports any that are missing.

## Files

- `day6_campusbite.ipynb` – Day 6 implementation and explanations.

## Example test messages

1. `What are the cafeteria timings?`
2. `I'm Ravi. I want 2 chicken biryanis for takeaway.`
3. `Good morning!`
4. `Is farmhouse pizza available?`

The results depend on the menu, FAQ data and tool implementations configured in Day 5.

## Important limitations

- This is a learning prototype, not a production cafeteria system.
- The graph's routing is new in Day 6; it does not by itself add persistent multi-turn memory. Reuse the Day 5 checkpoint/memory setup if needed.
- Order saving depends on the Day 5 `log_order` implementation. A local CSV log is not a live cafeteria point-of-sale system.
- There is no live payment processing, inventory reservation, kitchen integration or delivery tracking.

## Expected learning outcomes

By completing Day 6, you should understand:

1. Why a single general-purpose agent may not be ideal for every task.
2. How to classify user intent with structured model output.
3. How to create specialized agents with different tools and instructions.
4. How LangGraph conditional edges route a workflow.
5. How to extend an existing application without changing its core business problem.

**Day 6 outcome:** CampusBite becomes an intent-routed, multi-agent cafeteria assistant while continuing the project built in Days 3–5.
