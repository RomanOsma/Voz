import urllib.request

url = "http://192.168.1.16:17890/voz_web.html"
try:
    with urllib.request.urlopen(url, timeout=5) as resp:
        print("Status:", resp.status)
        data = resp.read().decode()
        print("First 200 chars:", data[:200])
except Exception as e:
    print("Error:", e)
