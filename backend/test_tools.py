import sys
import os

# Add parent dir to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from tools import list_tables, run_sql_query, run_python

def test():
    print("Testing list_tables...")
    res = list_tables()
    if "error" in res:
        print("Failed to list tables:", res["error"])
        return
    print(f"Success! Found {res['count']} tables. First 5 tables:")
    print(res["tables"][:5])
    
    print("\nTesting run_sql_query (safe)...")
    res_sql = run_sql_query("SELECT name, email, first_name FROM `tabUser` LIMIT 2")
    print("SQL output:", res_sql)
    
    print("\nTesting run_sql_query (blocked destructive)...")
    res_bad = run_sql_query("DROP TABLE `tabUser`")
    print("SQL output (should show error):", res_bad)
    
    print("\nTesting run_python (plotting)...")
    python_code = """
import matplotlib.pyplot as plt
import numpy as np

x = np.linspace(0, 10, 100)
y = np.sin(x)

plt.figure()
plt.plot(x, y)
plt.title("Sine Wave")
plt.savefig(plot_path)
plt.close()
print("Saved plot to", plot_path)
"""
    res_py = run_python(python_code)
    print("Python execution output:", res_py)

if __name__ == "__main__":
    test()
