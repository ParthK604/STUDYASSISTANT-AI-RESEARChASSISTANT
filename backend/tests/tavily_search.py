from backend.tools.web_search import tavily_tool

result1 = tavily_tool.invoke({"query": "Roger Federer", "max_results": 3, "topic": "general"})
print("--- First call done ---")

result2 = tavily_tool.invoke({"query": "Roger Federer", "max_results": 3, "topic": "general"})
print("--- Second call done ---")

print("Same result:", result1 == result2)