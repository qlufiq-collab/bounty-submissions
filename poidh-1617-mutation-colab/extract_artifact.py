#!/usr/bin/env python3
"""Extract the base64 artifact printed by the last notebook cell: extract_artifact.py <text file> <outdir>."""
import base64, hashlib, io, re, sys, tarfile, os
txt = open(sys.argv[1], encoding="utf-8", errors="replace").read()
m = re.search(r"ARTIFACT-SHA256\s+([0-9a-f]{64})\s+bytes\s+(\d+)", txt)
b = re.search(r"B64-BEGIN\s*(.*?)\s*B64-END", txt, re.S)
assert m and b, "artifact markers not found"
raw = base64.b64decode("".join(b.group(1).split()))
digest = hashlib.sha256(raw).hexdigest()
print("sha256", digest, "expected", m.group(1), "bytes", len(raw), "expected", m.group(2))
assert digest == m.group(1) and len(raw) == int(m.group(2)), "artifact checksum mismatch"
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
    t.extractall(out, filter="data")
    print("\n".join(f"{i.size:>9} {i.name}" for i in t.getmembers()))
open(os.path.join(out, "artifact.tar.gz"), "wb").write(raw)
