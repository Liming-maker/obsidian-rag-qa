import requests

print(requests.get("http://127.0.0.1:8080/health").json())
print(requests.post("http://127.0.0.1:8080/ask",json={"question":"用一句话解释rag"}).json())