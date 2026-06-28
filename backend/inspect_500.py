import urllib.request
import urllib.error

url = 'http://localhost:8000/api/produits/vedette/'
try:
    r = urllib.request.urlopen(url, timeout=10)
    print('STATUS', r.status)
    body = r.read().decode('utf-8', 'ignore')
    with open('tmp_500.html', 'w', encoding='utf-8') as f:
        f.write(body)
    print('BODY_SAVED')
except urllib.error.HTTPError as e:
    body = e.read().decode('utf-8', 'ignore')
    with open('tmp_500.html', 'w', encoding='utf-8') as f:
        f.write(body)
    print('HTTP', e.code)
    print('BODY_SAVED')
except Exception as e:
    print('ERR', type(e).__name__, e)
