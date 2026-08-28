# Step 1 : Imports and setup

import json
import logging
import os
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

#notes:json: Converts the AI's raw text output into usable Python data.
#logging: Prints and tracks what happens at each step so we can easily spot errors.
#os: Grabs your API key securely from my computer's system.
#pandas: Loads and reads data from our CSV files.
#dotenv: Reads our local .env file so the os module can find your hidden API keys.
#OpenAI: Sends the actual requests to DeepSeek (since DeepSeek uses OpenAI's code format).

logging.basicConfig(level=logging.INFO, format="%(message)s")


# Setup logging to see all tool calls and results

load_dotenv()
# this step reads the Deepseek_API_key from our .env file

#Step 2 :create the deep seek



client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)
# note
# base_url points the OpenAI at DeepSeek's servers instead of OpenAI's and the API key is read from environment not hardcoded like we spoke about in class


# STEP 3: Load the Inventory Data

# as mentioned above we added this step from the demo because the information in the demo was hardcoded, we are loading from the csv file

DATA_PATH = './data/products.csv'
inventory_df = pd.read_csv(DATA_PATH)

logging.info(f"Loaded {len(inventory_df)} products from inventory database")


# STEP 4: Define the Tool Functions
# knowing what i know now lanchain from reviewing the other demo and in class zoom the following code would have been shorter. I had to reiterate and change the code so many times for the following 

def check_inventory_status(product_id=None):
    if product_id:
        product = inventory_df[inventory_df['product_id'] == product_id]
        if product.empty:
            return {"status": "error", "message": f"Product {product_id} not found"}
        products_to_check = product
    else:
        products_to_check = inventory_df

    low_stock = products_to_check[
        products_to_check['quantity_on_hand'] < products_to_check['reorder_threshold']
    ]

    if low_stock.empty:
        return {"status": "success", "low_stock_count": 0, "products": []}
    else:
        return {
            "status": "success",
            "low_stock_count": len(low_stock),
            "products": low_stock[['product_id', 'name', 'quantity_on_hand', 'reorder_threshold', 'unit_cost', 'vendor']].to_dict('records')
        }


def calculate_reorder_amount(product_id):
    product = inventory_df[inventory_df['product_id'] == product_id]
    
    if product.empty:
        return {"status": "error", "message": f"Product {product_id} not found"}
    
    product_data = product.iloc[0]
    total_cost = product_data['standard_reorder_qty'] * product_data['unit_cost']
    
    return {
        "status": "success",
        "product_id": product_data['product_id'],
        "product_name": product_data['name'],
        "standard_reorder_qty": int(product_data['standard_reorder_qty']),
        "unit_cost": float(product_data['unit_cost']),
        "total_cost": round(total_cost, 2),
        "vendor": product_data['vendor']
    }


# STEP 5: Describe the Tools to the Model (tools Schema)

# The model only "sees" this. It never sees our Python code from step 4
# only this schema. That makes the "description" field very important

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_inventory_status",
            "description": "Query the inventory database to identify products below reorder threshold. Returns list of low-stock items with their current stock level, reorder threshold, unit cost, and vendor information.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "Optional: specific product SKU to check (e.g., 'SK-101'). If not provided, checks all products."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_reorder_amount",
            "description": "Calculate the recommended reorder quantity and total cost for a specific product based on standard reorder quantity and current unit cost.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "The product SKU (e.g., 'SK-101')"
                    }
                },
                "required": ["product_id"]
            }
        }
    }
]

# STEP 6: map tool name to real (tool_function)

# When the model requests a tool call, it sends back the tool's NAME as a string.
# This dictionary turns that string back into the actual Python function to run.

TOOL_FUNCTIONS = {
    "check_inventory_status": check_inventory_status,
    "calculate_reorder_amount": calculate_reorder_amount
}

# STEP 7: Ask the Model What to Do (call_llm)

# This is the REASON step of the loop.
# We send the conversation history + available tools to DeepSeek.
# DeepSeek looks at what's happened so far and decides:
#   can i call a tool? If yes, which one and with what arguements?
#   or just give the answer

def call_llm(messages):
    """
    Send conversation to DeepSeek, get back its next move.

    Args:
        messages: Conversation history (list of dicts with "role" and "content")

    Returns:
        The model's response message (with possible tool_calls)
    """
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=messages,
        tools=TOOLS,
        tool_choice="auto"
    )

    return response.choices[0].message


# STEP 8: Execute a Tool Call (execute_tool_call)

# This is the ACT step of the loop.
# When the model requests a tool call, it sends the arguments as a JSON STRING.
# We need to:
#   1. Parse that JSON string into a Python dict
#   2. Look up the real function in TOOL_FUNCTIONS
#   3. Call it with the arguments
#   4. Log what we're doing
#   5. Return the result so we can send it back to the model

def execute_tool_call(tool_name, arguments_json):
    """
    Execute a tool call requested by the model.

    Args:
        tool_name: Name of the tool (e.g., "check_inventory_status")
        arguments_json: Arguments as JSON string (the model sends this as a string)

    Returns:
        Result from running the tool
    """

    tool_input = json.loads(arguments_json)

    # Log what we're calling and with what arguments
    logging.info(f"  [TOOL CALL] {tool_name}({json.dumps(tool_input)})")

    # Check to see if the tool exists
    if tool_name not in TOOL_FUNCTIONS:
        result = f"Error: unknown tool '{tool_name}'"
    else:
    #call the function
        result = TOOL_FUNCTIONS[tool_name](**tool_input)

    # Log the result we got back
    logging.info(f"  [TOOL RESULT] {json.dumps(result, default=str)}")

    return result


# STEP 9: The Agent Loop - perceive reason act observe

#This loop tell the agent to repeat these 4 steps until it finishes the task or hits a amount of trys limit (max_steps):
#Perceive saves the chat history so the llm can  remember the conversation
#Reason: asks the llm what it wants to do next.
#Act: Runs a specific tool (if the llm ask it to do so) or stops to give the final answer.
#Observe: Feeds the tools result back into the chat history so the llM can see what happened


def agent_loop(messages, max_steps=3):
    final_response = None

    for step in range(max_steps):
        logging.info(f"\n--- Step {step + 1} ---")

        first_response = call_llm(messages=messages)
        messages.append(first_response.model_dump())

        if not first_response.tool_calls:
            final_response = first_response.content
            logging.info("✅ Model finished - no more tool calls needed")
            break

        if first_response.content:
            logging.info(f"  [MODEL REASONING] {first_response.content}")

        for tool_call in first_response.tool_calls:
            tool_name = tool_call.function.name
            tool_args = tool_call.function.arguments

            tool_result = execute_tool_call(tool_name, tool_args)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": str(tool_result)
            })

            final_response = tool_result

    return final_response


def main():
    user_request = "Check our inventory and identify which products need to be reordered. For each low-stock item, calculate how much we need to order."
    
    messages = [{"role": "user", "content": user_request}]
    print(f"User:\n{user_request}\n")
    
    final_response = agent_loop(messages, max_steps=15)
    print(f"Agent:\n{final_response}")


if __name__ == "__main__":
    main()