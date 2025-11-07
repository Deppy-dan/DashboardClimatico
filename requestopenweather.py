import requests

API_KEY = "5edc570fb7a5c76604ffb2ee88296033"
LAT, LON = -23.55, -46.63  # São Paulo, por exemplo

url = f"https://api.openweathermap.org/data/2.5/weather?lat={LAT}&lon={LON}&appid={API_KEY}&units=metric&lang=pt_br"
res = requests.get(url)
data = res.json()

print(data)  # 👈 Adicione isto para ver o retorno real

if res.status_code == 200:
    print(f"🌡️ {data['main']['temp']}°C, {data['weather'][0]['description']}")
else:
    print("Erro ao buscar dados:", data)