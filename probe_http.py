import requests
r = requests.get("https://httpbin.org/get",timeout=10)
print("状态码：",r.status_code)
print("类型：",type(r.json()))
print("解析字段：",r.json()["headers"]["Host"])
  