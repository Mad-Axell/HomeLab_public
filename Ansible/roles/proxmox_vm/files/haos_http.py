"""Set a previously unmanaged Home Assistant Core listener port."""

from pathlib import Path
import os
import sys
import tempfile

import yaml


port = int(sys.argv[1])
configuration = Path("/config/configuration.yaml")
original = configuration.read_text(encoding="utf-8")
parsed = yaml.compose(original)
if parsed is not None:
    for key, settings in parsed.value:
        if key.value != "http":
            continue
        if isinstance(settings, yaml.MappingNode):
            for name, value in settings.value:
                if name.value == "server_port" and value.value == str(port):
                    sys.exit(0)
        sys.exit("An existing HTTP configuration requires explicit coordination")

metadata = configuration.stat()
with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=configuration.parent, delete=False) as update:
    temporary = Path(update.name)
    update.write(f"{original.rstrip()}\n\nhttp:\n  server_port: {port}\n")

try:
    os.chmod(temporary, metadata.st_mode & 0o777)
    os.chown(temporary, metadata.st_uid, metadata.st_gid)
    temporary.replace(configuration)
finally:
    temporary.unlink(missing_ok=True)

print("CONFIG_UPDATED", flush=True)
