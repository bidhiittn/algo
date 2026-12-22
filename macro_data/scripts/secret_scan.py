"""Fails if a FRED-key-shaped string (32 hex) adjacent to 'api_key'/'FRED' or the literal key supplied via env SCAN_KEY appears in any file."""
import os, re, sys
root = sys.argv[1] if len(sys.argv) > 1 else '.'; lit = os.environ.get('SCAN_KEY', ''); pat = re.compile(r'(api_key|FRED_API_KEY)\s*[=:]\s*["\']?[0-9a-f]{32}\b', re.I); bad = []
for r, ds, fs in os.walk(root):
    ds[:] = [d for d in ds if d != '.git']
    for f in fs:
        p = os.path.join(r, f)
        try: t = open(p, errors='ignore').read()
        except Exception: continue
        if (lit and lit in t) or pat.search(t): bad.append(p)
print('SECRET FOUND in:', bad) if bad else print('secret scan clean'); sys.exit(1 if bad else 0)
