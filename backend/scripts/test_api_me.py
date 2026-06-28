import requests

try:
    response = requests.get('http://127.0.0.1:8000/api/auth/me/', timeout=10)
    print('status', response.status_code)
    print(response.text)
except Exception as exc:
    print('error', repr(exc))
