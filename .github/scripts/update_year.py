"""Keep the project years in the README files: 2026, then 2026–2027 and so on.

The years in the application itself come from the system clock.
"""

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

year = sys.argv[1] if len(sys.argv) > 1 else str(datetime.now(timezone.utc).year)
root = Path(__file__).resolve().parents[2]
for page in [root / "README.md", *sorted((root / "docs").glob("README.*.md"))]:
    before = page.read_text(encoding="utf-8")
    after = re.sub(
        r"^(© )(\d{4})(?:–\d{4})?(?= )",
        lambda match: match[1] + (match[2] if match[2] == year else f"{match[2]}–{year}"),
        before,
        flags=re.M,
    )
    if after != before:
        page.write_text(after, encoding="utf-8")
        print(f"{page.relative_to(root)}: {year}")
