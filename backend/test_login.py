import sys
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

response = client.post("/login/", data={"email": "sharv@techco.com", "password": "secure123"})
print("STATUS:", response.status_code)
print("RESPONSE:", response.json())
