import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'agroshop.settings.base')
import django
django.setup()
from django.contrib.auth import get_user_model
from agroshop.apps.clients.models import Client
User = get_user_model()
username = 'tester'
password = 'secret'
user = User.objects.filter(username=username).first()
if not user:
    user = User.objects.create_user(username=username, password=password, email='tester@example.com')
client = Client.objects.filter(user=user).first()
if not client:
    Client.objects.create(user=user, nom_complet='Tester', telephone='+22370000003')
print('created')
