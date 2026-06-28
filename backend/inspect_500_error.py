import urllib.request
import urllib.error
import re

url = 'http://127.0.0.1:8000/api/produits/vedette/'
try:
    urllib.request.urlopen(url, timeout=10)
    print('OK')
except urllib.error.HTTPError as e:
    html = e.read().decode('utf-8', 'ignore')
    m = re.search(r'<pre class="exception_value">(.*?)</pre>', html, re.S)
    if m:
        print('EXCEPTION:', m.group(1).strip())
    else:
        print('EXCEPTION: NOT FOUND')
    m2 = re.search(r'<td><span class="fname">(.*?)</span>, line (\d+), in', html, re.S)
    if m2:
        print('LOCATION:', m2.group(1), 'line', m2.group(2))
    else:
        print('LOCATION: NOT FOUND')
except Exception as e:
    print('ERR', type(e).__name__, e)
