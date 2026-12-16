"""Remove only the obsolete HTTP stanza written by the failed enrollment attempt."""

import os
from pathlib import Path
import shutil
import sys
import tempfile


configuration = Path("/config/configuration.yaml")
content = configuration.read_text(encoding="utf-8")
suffix = f"\n\nhttp:\n  server_port: {int(sys.argv[1])}\n"
if content.endswith(suffix):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=configuration.parent, delete=False) as update:
        temporary = Path(update.name)
        update.write(content.removesuffix(suffix) + "\n")
    try:
        metadata = configuration.stat()
        shutil.copystat(configuration, temporary)
        os.chown(temporary, metadata.st_uid, metadata.st_gid)
        temporary.replace(configuration)
    finally:
        temporary.unlink(missing_ok=True)
    print("REMOVED", flush=True)
