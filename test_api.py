import os
import requests
from dotenv import load_dotenv

load_dotenv()

url = "https://v3.football.api-sports.io/status"
headers = {"x-apisports-key": os.environ["API_FOOTBALL_KEY"]}

r = requests.get(url, headers=headers, timeout=10)
r.raise_for_status()
print(r.json())