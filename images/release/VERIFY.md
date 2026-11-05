# How to Verify KAIN_OS Release Downloads

Every official KAIN_OS release image is accompanied by a SHA256 checksum and a cryptographic Ed25519 signature.

## 1. Verify Checksum
Run the following command in terminal:
```bash
sha256sum -c SHA256SUMS
```

## 2. Verify Cryptographic Signature
```bash
python -c "
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

with open('developer_ed25519_pub.pem', 'rb') as f:
    pub = serialization.load_pem_public_key(f.read())
with open('SHA256SUMS', 'rb') as f:
    data = f.read()
with open('SHA256SUMS.sig', 'rb') as f:
    sig = f.read()

pub.verify(sig, data)
print('✓ KAIN_OS Release Authenticity Confirmed!')
"
```
