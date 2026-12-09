import httpx

url = "https://zh.wikipedia.org/w/api.php"
params = {"action": "query", "list": "search", "srsearch": "进程 线程", "srlimit": 3, "format": "json", "utf8": 1}
uas = [
    "ShuaXue-Search/1.0",
    "ShuaXue/1.0 (local educational app)",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
]
for ua in uas:
    try:
        r = httpx.get(url, params=params, headers={"User-Agent": ua, "Accept": "application/json"}, timeout=15)
        print(ua[:40], r.status_code, r.text[:80].replace("\n", " "))
    except Exception as exc:
        print(ua[:40], type(exc).__name__, exc)
