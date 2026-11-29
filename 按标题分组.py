data = [
    ("水果", "苹果"),
    ("水果", "香蕉"),
    ("动物", "猫"),
    ("动物", "狗"),
    ("动物", "兔子"),
    ("城市", "郑州")
]

groups={}

for title,sentence in data:
  if title not in groups:
    groups[title]=[]
  groups[title].append(sentence)

for title,items in groups.items():
  print(f"{title}:共有{len(items)}条")