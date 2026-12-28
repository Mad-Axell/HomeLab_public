"""Build a short-lived package archive against the actual guest dpkg status."""
from pathlib import Path
import re
import subprocess
import sys
import tarfile

root = Path(sys.argv[1]).resolve()
packages = sys.argv[2:]
if not packages or not all(re.fullmatch(r"[a-z0-9][a-z0-9.+-]+", x) for x in packages):
    sys.exit("Invalid package names")
for d in ("lists/partial", "archives/partial"):
    (root/d).mkdir(parents=True, exist_ok=True)
apt = ["apt-get", "-o", "Dir::State::status="+str(root/"status"),
       "-o", "Dir::State::lists="+str(root/"lists"),
       "-o", "Dir::Cache="+str(root),
       "-o", "Dir::Etc::sourcelist="+str(root/"sources.list"),
       "-o", "Dir::Etc::sourceparts=-", "-o", "APT::Get::List-Cleanup=0",
       "-o", "APT::Update::Error-Mode=any", "-o", "Acquire::Languages=none",
       "-o", "Acquire::Retries=2", "-o", "Acquire::http::Timeout=15",
       "-o", "Dir::State::extended_states="+str(root/"state")]
subprocess.run(apt+["update"], check=True, timeout=220)
subprocess.run(apt+["-y", "--download-only", "--no-install-recommends", "--no-remove",
                    "install", *packages], check=True, timeout=450)
files = sorted((root/"archives").glob("*.deb"))
if not files:
    sys.exit("No packages downloaded")
with tarfile.open(root/"packages.tar", "w") as archive:
    for f in files:
        archive.add(f, arcname=f.name)
print(len(files))
