import os
import json
import requests
from tools import TOOLS_MAP

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL_NAME = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

TOOLS_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "Lists tables in the database. Can filter by a search query to locate relevant tables.",
            "parameters": {
                "type": "object",
                "properties": {
                    "search_query": {
                        "type": "string",
                        "description": "Optional keyword to filter table names (case-insensitive)."
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_table_schema",
            "description": "Gets columns, constraints, and data types for a given table name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "The exact name of the table to describe."
                    }
                },
                "required": ["table_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_sql_query",
            "description": "Executes a SQL query on the database. Supports both read-only (SELECT) and modifying queries (UPDATE, INSERT, DELETE, etc.). Modifying queries will automatically prompt the user for permission in the UI.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql_query": {
                        "type": "string",
                        "description": "The complete SQL query to run."
                    }
                },
                "required": ["sql_query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "Executes python code for calculations, document generation, and server modifications (such as frappe.get_doc or document saves). Will automatically prompt the user for permission in the UI.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "The python code string to execute."
                    }
                },
                "required": ["code"]
            }
        }
    }
]

def prepare_messages_for_api(messages):
    """
    Format message history for the DeepSeek API.
    Specifically adheres to the 'Must-Pass-Back' rule:
    - Retain reasoning_content in assistant messages only if they contain tool_calls or if it is the last message.
    - Omit reasoning_content otherwise to avoid 400 Bad Request errors.
    """
    api_messages = []
    for i, msg in enumerate(messages):
        api_msg = {
            "role": msg["role"],
        }
        if "content" in msg:
            api_msg["content"] = msg["content"]
            
        if msg["role"] == "assistant":
            if "tool_calls" in msg and msg["tool_calls"]:
                api_msg["tool_calls"] = msg["tool_calls"]
            # Only include reasoning_content if there's a tool_call or it's the last message
            if "reasoning_content" in msg and msg["reasoning_content"]:
                if ( "tool_calls" in msg and msg["tool_calls"] ) or (i == len(messages) - 1):
                    api_msg["reasoning_content"] = msg["reasoning_content"]
                    
        elif msg["role"] == "tool":
            api_msg["tool_call_id"] = msg.get("tool_call_id")
            api_msg["name"] = msg.get("name")
            
        api_messages.append(api_msg)
    return api_messages

def run_agent_loop(user_prompt: str, chat_history: list = None, api_key: str = None):
    """
    Runs the ReAct (Reason + Act) loop using DeepSeek V4 Flash.
    Yields events in real-time:
    - {'type': 'thought_delta', 'content': '...'}
    - {'type': 'content_delta', 'content': '...'}
    - {'type': 'tool_call', 'name': '...', 'arguments': '...', 'id': '...'}
    - {'type': 'observation', 'content': '...', 'plot_url': '...'}
    - {'type': 'done', 'history': [...]}
    """
    current_api_key = api_key or DEEPSEEK_API_KEY or os.environ.get("DEEPSEEK_API_KEY", "")
    if not current_api_key:
        yield {"type": "error", "content": "DeepSeek API key is missing. Please provide it in the chat configuration."}
        return

    # Initialize messages list
    messages = []
    if chat_history:
        # Load previous history, cleaning up older reasoning contents to prevent API errors
        messages.extend(prepare_messages_for_api(chat_history))
        
    messages.append({"role": "user", "content": user_prompt})
    
    max_loops = 6
    loop_count = 0
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {current_api_key}"
    }
    
    while loop_count < max_loops:
        loop_count += 1
        
        # Prepare the payloads
        api_payload_messages = prepare_messages_for_api(messages)
        
        payload = {
            "model": MODEL_NAME,
            "messages": api_payload_messages,
            "tools": TOOLS_DEFINITIONS,
            "tool_choice": "auto",
            "stream": True
        }
        
        # Make the streaming request
        url = f"{DEEPSEEK_BASE_URL}/chat/completions"
        try:
            response = requests.post(url, headers=headers, json=payload, stream=True)
            if response.status_code != 200:
                error_msg = response.text
                try:
                    error_json = response.json()
                    error_msg = error_json.get("error", {}).get("message", error_msg)
                except Exception:
                    pass
                yield {"type": "error", "content": f"API Error ({response.status_code}): {error_msg}"}
                return
        except Exception as e:
            yield {"type": "error", "content": f"Connection error: {str(e)}"}
            return
            
        # Parse stream
        accumulated_content = ""
        accumulated_reasoning = ""
        accumulated_tool_calls = {}
        
        for line in response.iter_lines():
            if not line:
                continue
                
            line_str = line.decode("utf-8").strip()
            if not line_str.startswith("data:"):
                continue
                
            data_body = line_str[5:].strip()
            if data_body == "[DONE]":
                break
                
            try:
                chunk = json.loads(data_body)
                choice = chunk["choices"][0]
                delta = choice.get("delta", {})
                
                # Stream thought process (reasoning_content)
                if "reasoning_content" in delta and delta["reasoning_content"]:
                    reasoning_chunk = delta["reasoning_content"]
                    accumulated_reasoning += reasoning_chunk
                    yield {"type": "thought_delta", "content": reasoning_chunk}
                    
                # Stream content (final answer)
                if "content" in delta and delta["content"]:
                    content_chunk = delta["content"]
                    accumulated_content += content_chunk
                    yield {"type": "content_delta", "content": content_chunk}
                    
                # Accumulate tool calls
                if "tool_calls" in delta:
                    for tc in delta["tool_calls"]:
                        idx = tc.get("index", 0)
                        if idx not in accumulated_tool_calls:
                            accumulated_tool_calls[idx] = {
                                "id": tc.get("id", ""),
                                "type": "function",
                                "function": {
                                    "name": tc.get("function", {}).get("name", ""),
                                    "arguments": ""
                                }
                            }
                        if tc.get("id"):
                            accumulated_tool_calls[idx]["id"] = tc["id"]
                        if tc.get("function", {}).get("name"):
                            accumulated_tool_calls[idx]["function"]["name"] = tc["function"]["name"]
                        if tc.get("function", {}).get("arguments"):
                            accumulated_tool_calls[idx]["function"]["arguments"] += tc["function"]["arguments"]
                            
            except Exception as e:
                # Silently ignore parsing errors for non-conforming lines
                continue
                
        # Close the stream
        response.close()
        
        # Build assistant message object
        assistant_message = {
            "role": "assistant",
            "content": accumulated_content or None
        }
        if accumulated_reasoning:
            assistant_message["reasoning_content"] = accumulated_reasoning
            
        tool_calls_list = list(accumulated_tool_calls.values())
        if tool_calls_list:
            assistant_message["tool_calls"] = tool_calls_list
            
        messages.append(assistant_message)
        
        # If no tool calls, the ReAct loop has finished
        if not tool_calls_list:
            break
            
        # Execute tool calls
        for tc in tool_calls_list:
            tool_name = tc["function"]["name"]
            tool_id = tc["id"]
            tool_args_str = tc["function"]["arguments"]
            
            yield {"type": "tool_call", "name": tool_name, "arguments": tool_args_str, "id": tool_id}
            
            # Parse arguments
            try:
                tool_args = json.loads(tool_args_str) if tool_args_str else {}
            except Exception:
                tool_args = {}
                
            # Execute tool
            if tool_name in TOOLS_MAP:
                try:
                    tool_func = TOOLS_MAP[tool_name]
                    # Tool executes
                    observation_result = tool_func(**tool_args)
                    
                    # Serialize result
                    if isinstance(observation_result, dict):
                        observation_str = json.dumps(observation_result, indent=2)
                        plot_url = observation_result.get("plot_url")
                    else:
                        observation_str = str(observation_result)
                        plot_url = None
                        
                    yield {"type": "observation", "content": observation_str, "plot_url": plot_url, "id": tool_id}
                    
                    # Append tool message to history
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "name": tool_name,
                        "content": observation_str
                    })
                except Exception as e:
                    err_str = f"Error executing tool '{tool_name}': {str(e)}\n{traceback.format_exc()}"
                    yield {"type": "observation", "content": err_str, "id": tool_id}
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "name": tool_name,
                        "content": err_str
                    })
            else:
                err_str = f"Tool '{tool_name}' not found."
                yield {"type": "observation", "content": err_str, "id": tool_id}
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "name": tool_name,
                    "content": err_str
                })
                
    yield {"type": "done", "history": messages}
