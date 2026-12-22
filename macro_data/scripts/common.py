import os, sys, time, json, datetime as dt, requests
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
def utcnow(): return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def fred_key():
    k = os.environ.get('FRED_API_KEY')
    if not k:
        try:
            for l in open(os.path.join(ROOT, '.env')):
                if l.startswith('FRED_API_KEY='): k = l.split('=', 1)[1].strip()
        except FileNotFoundError: pass
    if not k or k == 'your_fred_api_key_here': sys.exit('FRED_API_KEY not set (env var or local .env)')
    return k
def get(url, params, log, tries=5):
    safe = {k: v for k, v in params.items() if k != 'api_key'}          # never log the key
    for i in range(tries):
        r = requests.get(url, params=params, timeout=60); log.append(dict(utc=utcnow(), url=url, params=json.dumps(safe), status=r.status_code))
        if r.status_code == 200: return r.json()
        if r.status_code in (429, 500, 502, 503, 504): time.sleep(2 ** i); continue
        raise RuntimeError(f'{url} -> HTTP {r.status_code}')   # message excludes key
    raise RuntimeError(f'{url}: retries exhausted')
