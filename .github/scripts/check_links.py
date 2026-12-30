"""Local links and images in the README files and docs must point to existing files."""

import re
from pathlib import Path
from urllib.parse import unquote

root = Path(__file__).resolve().parents[2]
pages = [root / "README.md", root / "command/README.md", *sorted((root / "docs").glob("*.md"))]
errors = []
for page in pages:
    text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
    links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text)
    for link in links:
        if re.match(r"[a-z][a-z0-9+.-]*:|#", link, re.I):
            continue
        if not (page.parent / unquote(link.split("#")[0])).exists():
            errors.append(f"{page.relative_to(root)}: missing {link}")
if errors:
    raise SystemExit("\n".join(errors))
print(f"OK: {len(pages)} pages")
