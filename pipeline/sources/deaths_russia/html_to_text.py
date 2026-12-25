"""Text of a saved web page. usage: html_to_text.py FILE"""

import html
import re
import sys

b = open(sys.argv[1], "rb").read()
t = b.decode("utf8", "replace") if b"utf-8" in b[:3000].lower() else b.decode("cp1251", "replace")
t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
t = re.sub(r"(?i)<(br|/p|/div|/tr|/li|/h\d)[^>]*>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", " ", t))
print("\n".join(" ".join(l.split()) for l in t.split("\n") if l.strip()))
