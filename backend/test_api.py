import requests

url = "http://127.0.0.1:8000/chat/"
payload = {
    "message": "What is the hostel fee policy?",
    "role": "user",
    "conversation_id": "test1"
}

resp = requests.post(url, json=payload)
print(resp.json())
