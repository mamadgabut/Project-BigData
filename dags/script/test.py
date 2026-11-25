import requests

url = "https://voi.id/artikel/indeks?channel=ALL&tanggal=&page=0"

response = requests.get(
    url,
    headers={
        "User-Agent": "Mozilla/5.0"
    },
    timeout=20
)

print("Status:", response.status_code)
print("Final URL:", response.url)
print("Content-Type:", response.headers.get("Content-Type"))
print("Server:", response.headers.get("Server"))
print("Response:", response.text[:1000])