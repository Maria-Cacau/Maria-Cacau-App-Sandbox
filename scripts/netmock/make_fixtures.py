"""Throwaway fixtures for the run: a fake service account with its own RSA key (the addon verifies the
JWT the app signs with it) and the fake sheet. Nothing here is a real credential."""
import json
import shutil
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

work = Path(sys.argv[1])
fixtures = work / 'fixtures'
fixtures.mkdir(parents=True, exist_ok=True)
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
(fixtures / 'sa_public.pem').write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
(fixtures / 'service_account.json').write_text(json.dumps({
    'type': 'service_account', 'project_id': 'netlab-fake', 'private_key_id': 'netlabfake0001', 'private_key': pem,
    'client_email': 'netlab@netlab-fake.iam.gserviceaccount.com', 'client_id': '000',
    'token_uri': 'https://oauth2.googleapis.com/token'}))
shutil.copy(Path(__file__).with_name('sheet.json'), work / 'sheet.json')
