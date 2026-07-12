import os
import re
import sys
import io
import json
import uuid
import traceback
import requests
from werkzeug.wrappers import Response
import frappe

def get_api_key(passed_key=None):
    """Retrieves DeepSeek API key from passed arg, frappe.conf, env, or .env file."""
    if passed_key and passed_key.strip():
        return passed_key
        
    # 1. Check frappe.conf
    conf_key = frappe.conf.get("deepseek_api_key")
    if conf_key:
        return conf_key
        
    # 2. Check environment variable
    env_key = os.environ.get("DEEPSEEK_API_KEY", "")
    if env_key:
        return env_key
        
    # 3. Check dynamic path to .env file in app folders
    try:
        app_path = frappe.get_app_path("ai_assistant")
        paths_to_check = [
            os.path.join(app_path, "..", "backend", ".env"),
            os.path.join(app_path, "..", ".env"),
            os.path.join(app_path, ".env"),
        ]
        for path in paths_to_check:
            if os.path.exists(path):
                with open(path, "r") as f:
                    for line in f:
                        if line.startswith("DEEPSEEK_API_KEY="):
                            return line.split("=", 1)[1].strip()
    except Exception:
        pass
        
    return ""

# ─────────────────────────────────────────────────────────────────────────────
# TOOLS IMPLEMENTATION
# ─────────────────────────────────────────────────────────────────────────────

def list_tables(search_query: str = None):
    """Lists tables in the database. Can filter by a search query."""
    try:
        tables = frappe.db.get_tables()
        if search_query:
            search_query = search_query.lower()
            tables = [t for t in tables if search_query in t.lower()]
        return {"tables": tables, "count": len(tables)}
    except Exception as e:
        return {"error": str(e)}

def get_table_schema(table_name: str):
    """Gets columns and data types for a given table name."""
    try:
        schema = frappe.db.sql(f"DESCRIBE `{table_name}`", as_dict=True)
        return {"table": table_name, "columns": schema}
    except Exception as e:
        return {"error": str(e)}

def run_sql_query(sql_query: str):
    """Executes a safe read-only SQL query on the database."""
    clean_query = sql_query.strip().lower()
    
    # 1. Start check
    allowed_starts = ('select', 'show', 'describe', 'explain')
    if not clean_query.startswith(allowed_starts):
        return {"error": "Query must start with SELECT, SHOW, DESCRIBE, or EXPLAIN for safety."}
        
    # 2. Block destructive words
    blocked_words = ['insert', 'update', 'delete', 'drop', 'alter', 'truncate', 'replace', 'create', 'rename', 'grant', 'revoke', 'load_file', 'outfile', 'dumpfile']
    for word in blocked_words:
        if re.search(r'\b' + re.escape(word) + r'\b', clean_query):
            return {"error": f"Destructive SQL operations are blocked: found '{word}'."}
            
    try:
        result = frappe.db.sql(sql_query, as_dict=True)
        return {"success": True, "rows": result, "count": len(result)}
    except Exception as e:
        return {"error": str(e)}

def run_python(code: str):
    """Executes python code for calculations, data analysis, and plotting."""
    plots_dir = frappe.get_app_path("ai_assistant", "public", "plots")
    os.makedirs(plots_dir, exist_ok=True)
    
    downloads_dir = frappe.get_site_path("public", "files", "downloads")
    os.makedirs(downloads_dir, exist_ok=True)
    
    # Track existing files in /tmp/ and downloads_dir to detect new ones
    tmp_before = set(os.listdir("/tmp")) if os.path.exists("/tmp") else set()
    downloads_before = set(os.listdir(downloads_dir)) if os.path.exists(downloads_dir) else set()
    
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    redirected_output = io.StringIO()
    redirected_error = io.StringIO()
    
    sys.stdout = redirected_output
    sys.stderr = redirected_error
    
    plot_filename = f"plot_{uuid.uuid4().hex[:8]}.png"
    plot_path = os.path.join(plots_dir, plot_filename)
    plot_url_path = f"/assets/ai_assistant/plots/{plot_filename}"
    
    # Context
    local_vars = {
        "frappe": frappe,
        "plot_path": plot_path,
        "plot_url": plot_url_path,
        "downloads_dir": downloads_dir
    }
    
    # Inject common libraries
    try:
        import pandas as pd
        local_vars["pd"] = pd
    except ImportError:
        pass
        
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        local_vars["plt"] = plt
    except ImportError:
        pass
        
    try:
        import numpy as np
        local_vars["np"] = np
    except ImportError:
        pass
        
    success = True
    try:
        exec(code, globals(), local_vars)
    except Exception as e:
        success = False
        print(traceback.format_exc(), file=sys.stderr)
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        
    stdout_val = redirected_output.getvalue()
    stderr_val = redirected_error.getvalue()
    
    # Auto-save active matplotlib figure if script plotted but forgot to save to plot_path
    if not os.path.exists(plot_path):
        try:
            import matplotlib.pyplot as plt
            if plt.get_fignums():
                plt.savefig(plot_path)
                plt.close('all')
        except Exception:
            pass

    plot_url = None
    if os.path.exists(plot_path):
        plot_url = plot_url_path
        
    # Track and move new files
    tmp_after = set(os.listdir("/tmp")) if os.path.exists("/tmp") else set()
    downloads_after = set(os.listdir(downloads_dir)) if os.path.exists(downloads_dir) else set()
    
    new_tmp_files = tmp_after - tmp_before
    for f in new_tmp_files:
        src = os.path.join("/tmp", f)
        if os.path.isfile(src):
            dst = os.path.join(downloads_dir, f)
            try:
                import shutil
                shutil.move(src, dst)
                downloads_after.add(f)
            except Exception:
                pass
                
    new_files = list(downloads_after - downloads_before)
    download_urls = {f: f"/files/downloads/{f}" for f in new_files}
        
    return {
        "success": success,
        "stdout": stdout_val,
        "stderr": stderr_val,
        "plot_url": plot_url,
        "download_urls": download_urls
    }

TOOLS_MAP = {
    "list_tables": list_tables,
    "get_table_schema": get_table_schema,
    "run_sql_query": run_sql_query,
    "run_python": run_python
}

# ─────────────────────────────────────────────────────────────────────────────
# REACT REASONING AGENT LOOP
# ─────────────────────────────────────────────────────────────────────────────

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
            if "reasoning_content" in msg and msg["reasoning_content"]:
                if ("tool_calls" in msg and msg["tool_calls"]) or (i == len(messages) - 1):
                    api_msg["reasoning_content"] = msg["reasoning_content"]
                    
        elif msg["role"] == "tool":
            api_msg["tool_call_id"] = msg.get("tool_call_id")
            api_msg["name"] = msg.get("name")
            
        api_messages.append(api_msg)
    return api_messages


@frappe.whitelist()
def run_ai_chat(prompt=None, history=None, api_key=None):
    """
    Whitelisted HTTP endpoint that streams the ReAct loop events.
    Bypasses standard JSON handler and yields Server-Sent Events (SSE).
    """
    # Verify current user is System Manager
    if "System Manager" not in frappe.get_roles():
        frappe.throw("Not authorized. System Manager role is required.", frappe.PermissionError)

    current_api_key = get_api_key(api_key)
    if not current_api_key:
        def err_gen():
            yield f"data: {json.dumps({'type': 'error', 'content': 'DeepSeek API key is missing. Set deepseek_api_key in common_site_config.json or pass it in settings.'})}\n\n"
        return Response(err_gen(), mimetype='text/event-stream')

    # Parse history if stringified
    if isinstance(history, str):
        try:
            history = json.loads(history)
        except Exception:
            history = None

    def event_stream_generator():
        # Setup conversation history
        SYSTEM_PROMPT = (
            "You are Virgo, an intelligent business assistant integrated into ERPNext. "
            "Your purpose is to help the user explore the database, analyze business data, run calculations, generate visual charts, and perform database and server operations.\n\n"
            "DATABASE AND SERVER OPERATIONS (READ & WRITE):\n"
            "You are fully authorized to perform database modification actions (such as UPDATE, INSERT, DELETE) and execute Python server scripts (which can create, save, or submit documents). "
            "When you choose to call run_sql_query (with a write operation like UPDATE) or run_python, the system will automatically handle the authorization: it will pause and display a permission dialog to the user for approval. "
            "Therefore, DO NOT tell the user that you are read-only or cannot perform write/modify operations. Instead, directly generate the appropriate run_sql_query or run_python call when requested. The user will review and approve it in the UI.\n\n"
            "DOCUMENT GENERATION GUIDELINES:\n"
            "When the user's request implies they want a document, report, spreadsheet, or download, you should write Python code using `run_python` to save the file into the `downloads_dir` directory. Choose the appropriate format based on the use case:\n"
            "- Excel (.xlsx): Use when the user asks for raw data, tabular lists, structured grids, datasets, transaction logs, or spreadsheet calculations. (Use `pandas` and save to `os.path.join(downloads_dir, 'filename.xlsx')`).\n"
            "- Word (.docx): Use when the user asks for text summaries, narrative reviews, memos, letters, notes, descriptions, or business plans. (Use `docx` and save to `os.path.join(downloads_dir, 'filename.docx')`).\n"
            "- PDF (.pdf): Use when the user asks for printable reports, formal invoices, receipts, dashboard summaries, charts with tables, or finalized official documents. (Use `frappe.utils.pdf.get_pdf()` to compile HTML and save to `os.path.join(downloads_dir, 'filename.pdf')`).\n\n"
            "Always extract the exact download link path from the `download_urls` dictionary returned in the tool's observation response. You MUST use that exact path in your final markdown link (e.g. `[Download Description](/files/downloads/filename.ext)`) instead of hardcoding a guess."
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        if history:
            messages.extend(prepare_messages_for_api(history))
            
        if prompt:
            messages.append({"role": "user", "content": prompt})
        
        max_loops = 50
        loop_count = 0
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {current_api_key}"
        }
        
        model_name = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
        base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        
        while loop_count < max_loops:
            loop_count += 1
            api_payload_messages = prepare_messages_for_api(messages)
            
            payload = {
                "model": model_name,
                "messages": api_payload_messages,
                "tools": TOOLS_DEFINITIONS,
                "tool_choice": "auto",
                "stream": True
            }
            
            # Request DeepSeek
            try:
                response = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, stream=True)
                if response.status_code != 200:
                    error_text = response.text
                    try:
                        error_text = response.json().get("error", {}).get("message", error_text)
                    except Exception:
                        pass
                    yield f"data: {json.dumps({'type': 'error', 'content': f'API Error: {error_text}'})}\n\n"
                    return
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'content': f'Connection error: {str(e)}'})}\n\n"
                return
                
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
                    
                    if "reasoning_content" in delta and delta["reasoning_content"]:
                        reason_chunk = delta["reasoning_content"]
                        accumulated_reasoning += reason_chunk
                        yield f"data: {json.dumps({'type': 'thought_delta', 'content': reason_chunk})}\n\n"
                        
                    if "content" in delta and delta["content"]:
                        content_chunk = delta["content"]
                        accumulated_content += content_chunk
                        yield f"data: {json.dumps({'type': 'content_delta', 'content': content_chunk})}\n\n"
                        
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
                except Exception:
                    continue
                    
            response.close()
            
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
            
            if not tool_calls_list:
                break
                
            # Run Tools
            for tc in tool_calls_list:
                tool_name = tc["function"]["name"]
                tool_id = tc["id"]
                tool_args_str = tc["function"]["arguments"]
                
                yield f"data: {json.dumps({'type': 'tool_call', 'name': tool_name, 'arguments': tool_args_str, 'id': tool_id})}\n\n"
                
                try:
                    tool_args = json.loads(tool_args_str) if tool_args_str else {}
                except Exception:
                    tool_args = {}
                
                # Check for permission-requiring operations
                requires_permission = False
                if tool_name == "run_python":
                    requires_permission = True
                elif tool_name == "run_sql_query":
                    sql_query = tool_args.get("sql_query", "")
                    clean_query = sql_query.strip().lower()
                    allowed_starts = ('select', 'show', 'describe', 'explain')
                    if not clean_query.startswith(allowed_starts) or any(
                        re.search(r'\b' + re.escape(word) + r'\b', clean_query) 
                        for word in ['insert', 'update', 'delete', 'drop', 'alter', 'truncate', 'replace', 'create', 'rename', 'grant', 'revoke', 'load_file', 'outfile', 'dumpfile']
                    ):
                        requires_permission = True
                
                if requires_permission:
                    yield f"data: {json.dumps({'type': 'permission_request', 'name': tool_name, 'arguments': tool_args_str, 'id': tool_id})}\n\n"
                    yield f"data: {json.dumps({'type': 'done', 'history': messages})}\n\n"
                    return
                    
                if tool_name in TOOLS_MAP:
                    try:
                        observation_result = TOOLS_MAP[tool_name](**tool_args)
                        
                        if isinstance(observation_result, dict):
                            observation_str = frappe.as_json(observation_result, indent=2)
                            plot_url = observation_result.get("plot_url")
                        else:
                            observation_str = str(observation_result)
                            plot_url = None
                            
                        yield f"data: {json.dumps({'type': 'observation', 'content': observation_str, 'plot_url': plot_url, 'id': tool_id})}\n\n"
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_id,
                            "name": tool_name,
                            "content": observation_str
                        })
                    except Exception as e:
                        err_str = f"Error: {str(e)}"
                        yield f"data: {json.dumps({'type': 'observation', 'content': err_str, 'id': tool_id})}\n\n"
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_id,
                            "name": tool_name,
                            "content": err_str
                        })
                else:
                    err_str = f"Tool '{tool_name}' not found."
                    yield f"data: {json.dumps({'type': 'observation', 'content': err_str, 'id': tool_id})}\n\n"
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "name": tool_name,
                        "content": err_str
                    })
                    
        yield f"data: {json.dumps({'type': 'done', 'history': messages})}\n\n"
        
    return Response(event_stream_generator(), mimetype='text/event-stream')


@frappe.whitelist()
def execute_approved_tool(tool_name, tool_args):
    """Executes a database/server modifying tool that has been approved by the user."""
    # Verify current user is System Manager
    if "System Manager" not in frappe.get_roles():
        frappe.throw("Not authorized. System Manager role is required.", frappe.PermissionError)
        
    try:
        args = json.loads(tool_args) if isinstance(tool_args, str) else tool_args
    except Exception:
        args = {}
        
    if tool_name == "run_sql_query":
        # Bypassing the safety restriction since the user approved this query
        sql_query = args.get("sql_query", "")
        try:
            result = frappe.db.sql(sql_query, as_dict=True)
            frappe.db.commit()
            return {"success": True, "rows": result, "count": len(result) if isinstance(result, list) else 0}
        except Exception as e:
            return {"error": str(e)}
            
    elif tool_name == "run_python":
        # Executing python code
        code = args.get("code", "")
        try:
            res = run_python(code)
            frappe.db.commit()
            return res
        except Exception as e:
            return {"error": str(e), "traceback": traceback.format_exc()}
            
    else:
        # Fallback to standard execution map
        if tool_name in TOOLS_MAP:
            try:
                res = TOOLS_MAP[tool_name](**args)
                frappe.db.commit()
                return res
            except Exception as e:
                return {"error": str(e)}
                
    return {"error": f"Tool '{tool_name}' is not supported or not found."}
