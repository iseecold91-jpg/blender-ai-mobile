"""Prints whether a screenshot is blank, plus a small base64 JPEG of it for the job log."""
import base64
import io
import sys

from PIL import Image

image = Image.open(sys.argv[1]).convert("RGB")
colors = len(set(image.resize((200, 200)).getdata()))
print(f"{sys.argv[2]} screenshot: {image.size}, {colors} distinct colours")
image.thumbnail((640, 640))
buffer = io.BytesIO()
image.save(buffer, "JPEG", quality=45)
print(f"IMAGE-{sys.argv[2]} {base64.b64encode(buffer.getvalue()).decode()}")
