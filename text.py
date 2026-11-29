def file_read (file_path):
  lines=[]
  with open(file_path,'r',encoding='utf-8') as f:
    for line in f:
      lines.append(line)
    total=len(lines)
    print(f"总行数{total}")
  for i in range(min(5,total)):
    print(lines[i],end="")

file_read("text.md")
