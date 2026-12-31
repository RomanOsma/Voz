import urllib.request, json

url = "http://127.0.0.1:17890/hablar"
body = json.dumps({"texto": "Hola Román, prueba desde el móvil"}).encode("utf-8")
req = urllib.request.Request(url, data=body, method="POST")
req.add_header("Content-Type", "application/json")

try:
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = resp.read().decode()
        print("Respuesta JSON:", data)
except Exception as e:
    print("Error:", e)