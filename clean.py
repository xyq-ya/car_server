with open("ry.py", "rb") as f:
    raw = f.read()

try:
    clean = raw.decode("utf-8")
except UnicodeDecodeError as e:
    print("解码错误:", e)
    clean = raw.decode("utf-8", errors="replace")

with open("ry_cleaned.py", "w", encoding="utf-8") as f:
    f.write(clean)

