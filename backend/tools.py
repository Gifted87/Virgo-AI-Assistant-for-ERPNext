import json
import os
import re
import sys
import io
import traceback
import uuid
import pymysql

# Path to site config for database connection
SITE_CONFIG_PATH = "/home/erpnext/frappe-bench/sites/site1.local/site_config.json"
STATIC_DIR = "/home/erpnext/frappe-bench/apps/ai_assistant/backend/static/plots"

def get_db_connection():
    """Establishes a connection to the MariaDB database using ERPNext site config."""
    if not os.path.exists(SITE_CONFIG_PATH):
        raise FileNotFoundError(f"Site config not found at {SITE_CONFIG_PATH}")
        
    with open(SITE_CONFIG_PATH, "r") as f:
        config = json.load(f)
        
    connection = pymysql.connect(
        host=config.get("db_host", "127.0.0.1"),
        user=config.get("db_name"),
        password=config.get("db_password"),
        database=config.get("db_name"),
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    return connection

def list_tables(search_query: str = None):
    """
    Lists tables in the database.
    If search_query is provided, filters table names containing this query (case-insensitive).
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            tables = [list(row.values())[0] for row in cursor.fetchall()]
        conn.close()
        
        if search_query:
            search_query = search_query.lower()
            tables = [t for t in tables if search_query in t.lower()]
            
        return {"tables": tables, "count": len(tables)}
    except Exception as e:
        return {"error": str(e)}

def get_table_schema(table_name: str):
    """
    Returns the columns and types of the specified table.
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute(f"DESCRIBE `{table_name}`")
            schema = cursor.fetchall()
        conn.close()
        return {"table": table_name, "columns": schema}
    except Exception as e:
        return {"error": str(e)}

def run_sql_query(sql_query: str):
    """
    Executes a read-only SQL query on the database.
    Contains safety guardrails to prevent destructive actions (INSERT, UPDATE, DELETE, etc.).
    """
    # Safety checks
    clean_query = sql_query.strip().lower()
    
    # 1. Must start with safe query commands
    allowed_starts = ('select', 'show', 'describe', 'explain')
    if not clean_query.startswith(allowed_starts):
        return {"error": "Query must start with SELECT, SHOW, DESCRIBE, or EXPLAIN for safety."}
        
    # 2. Block destructive words
    blocked_words = ['insert', 'update', 'delete', 'drop', 'alter', 'truncate', 'replace', 'create', 'rename', 'grant', 'revoke', 'load_file', 'outfile', 'dumpfile']
    for word in blocked_words:
        if re.search(r'\b' + re.escape(word) + r'\b', clean_query):
            return {"error": f"Destructive SQL operations are blocked: found '{word}'."}
            
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute(sql_query)
            result = cursor.fetchall()
        conn.close()
        return {"success": True, "rows": result, "count": len(result)}
    except Exception as e:
        return {"error": str(e)}

def run_python(code: str):
    """
    Executes arbitrary Python code for analysis and plotting.
    Standard output/error and matplotlib plots are captured and returned.
    """
    os.makedirs(STATIC_DIR, exist_ok=True)
    
    # Redirect stdout and stderr
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    redirected_output = io.StringIO()
    redirected_error = io.StringIO()
    
    sys.stdout = redirected_output
    sys.stderr = redirected_error
    
    plot_filename = f"plot_{uuid.uuid4().hex[:8]}.png"
    plot_path = os.path.join(STATIC_DIR, plot_filename)
    plot_url_path = f"/static/plots/{plot_filename}"
    
    # Define local execution context
    local_vars = {
        "get_db_connection": get_db_connection,
        "plot_path": plot_path,
        "plot_url": plot_url_path
    }
    
    # Inject libraries if available
    try:
        import pandas as pd
        local_vars["pd"] = pd
    except ImportError:
        pass
        
    try:
        import matplotlib
        matplotlib.use('Agg') # Non-interactive mode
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
    
    # Check if plot was saved to plot_path
    plot_url = None
    if os.path.exists(plot_path):
        plot_url = plot_url_path
        
    return {
        "success": success,
        "stdout": stdout_val,
        "stderr": stderr_val,
        "plot_url": plot_url
    }

# Mapping of tools for the agent runner
TOOLS_MAP = {
    "list_tables": list_tables,
    "get_table_schema": get_table_schema,
    "run_sql_query": run_sql_query,
    "run_python": run_python
}
