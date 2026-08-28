# Camera Store Inventory Agent

A tool-calling AI agent that checks a camera store's inventory, flags
products below their reorder threshold, and calculates how much to reorder.
Built as a hands-on exercise in giving a language model real tools to call
rather than hardcoded logic.

## How It Works

The agent runs a perceive, reason, act, observe loop:

1. It's given a plain-language task ("check inventory and figure out what
   needs reordering").
2. The model (DeepSeek, accessed through OpenAI's client library) decides
   which tool to call and with what arguments. It never sees the underlying
   Python code, only the tool schema.
3. Python executes the requested tool against the inventory CSV and returns
   the result.
4. The model reads that result and decides its next move: call another
   tool, or give a final answer.

## Tools the Agent Can Call

| Tool | Purpose |
|---|---|
| `check_inventory_status(product_id=None)` | Finds products (one or all) where stock has fallen below the reorder threshold |
| `calculate_reorder_amount(product_id)` | Calculates the standard reorder quantity and total cost for a given product |

## Repo Contents

| Path | Description |
|---|---|
| [`inventory_agent.py`](inventory_agent.py) | The agent: tool definitions, the agent loop, and the entry point |
| [`data/products.csv`](data/products.csv) | Sample inventory data (20 camera store SKUs across cameras, lenses, memory cards, bags, tripods, batteries, lighting, and audio) |
| `requirements.txt` | Python dependencies |
| `.env.example` | Template for the API key the agent needs |

## Running It

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# then edit .env and add your own DEEPSEEK_API_KEY
# get one at https://platform.deepseek.com/

python inventory_agent.py
```

The agent will check all 20 products in `data/products.csv`, identify the
ones under their reorder threshold, and report back how much to reorder and
at what cost. Swap in your own CSV (same columns) to point it at a
different inventory.

## Tech Stack

Python 3, pandas, the OpenAI Python client (pointed at DeepSeek's API),
python-dotenv.

## About This Project

Built as an individual exercise in tool-calling agent design for a data
analytics course. All code is my own work.
