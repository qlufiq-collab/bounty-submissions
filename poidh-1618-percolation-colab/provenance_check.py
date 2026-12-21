import subprocess, hashlib, json, os
REPO = "/content/DartLab-Genome"
if not os.path.isdir(REPO):
    subprocess.run(["git", "clone", "--quiet", "https://github.com/ivxxbeats/DartLab-Genome.git", REPO], check=True)
subprocess.run(["git", "-C", REPO, "checkout", "--quiet", "v0.1.0-preview"], check=True)
ENG = REPO + "/engines/six-engine-preview"
sums = json.load(open(ENG + "/SHA256SUMS.json"))
sha = lambda b: hashlib.sha256(b).hexdigest()
def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True).stdout.strip()

print("HEAD", git("rev-parse", "HEAD"))
ok, bad = [], []
for name, want in sums.items():
    (ok if sha(open(os.path.join(ENG, name), "rb").read()) == want else bad).append(name)
print("files hashed", len(sums), "| match", len(ok), "| mismatch", bad)
print("engine sources match:", all(n in ok for n in ["regret_matching.py", "push_sum.py", "ramsey.py", "connectivity.py", "queue_mm1.py", "causal.py"]))

name = "WINDOWS-RESOURCE-AUDIT.json"
raw = open(os.path.join(ENG, name), "rb").read()
want = sums[name]
crlf = raw.count(b"\r\n")
lf = raw.count(b"\n") - crlf
print("file", name, "| bytes", len(raw), "| CRLF", crlf, "| bare LF", lf, "| recorded sha", want[:16], "| actual sha", sha(raw)[:16])
variants = {
    "as checked out": raw,
    "CRLF->LF": raw.replace(b"\r\n", b"\n"),
    "LF->CRLF": raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"),
    "strip trailing newline": raw.rstrip(b"\r\n"),
    "add trailing newline": raw.rstrip(b"\r\n") + b"\n",
}
for label, b in variants.items():
    print("  variant", label, "->", "MATCHES recorded hash" if sha(b) == want else "no match")
try:
    obj = json.loads(raw)
    for label, text in {"json indent=2": json.dumps(obj, indent=2), "json indent=2 sort_keys": json.dumps(obj, indent=2, sort_keys=True), "json compact": json.dumps(obj, separators=(",", ":"))}.items():
        for nl in ("", "\n"):
            if sha((text + nl).encode()) == want:
                print("  re-serialised variant matches:", label, repr(nl))
except ValueError as e:
    print("  not valid JSON:", e)
print("git ls-files --eol:", git("ls-files", "--eol", "engines/six-engine-preview/" + name))
print("history of the audit file:")
print(git("log", "--format=%h %ad %s", "--date=short", "--", "engines/six-engine-preview/" + name))
print("history of SHA256SUMS.json:")
print(git("log", "--format=%h %ad %s", "--date=short", "--", "engines/six-engine-preview/SHA256SUMS.json"))
