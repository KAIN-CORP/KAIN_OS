# Verify KAIN_OS Images

These files are built x86_64 images. ARM device images are not part of this release.

## Check file hashes

```bash
sha256sum -c SHA256SUMS
```

## Verify the manifest signature

The Ed25519 public key is included as `developer_ed25519_pub.pem`. For authenticity, compare its fingerprint through a separately trusted channel.

```python
from cryptography.hazmat.primitives import serialization
pub = serialization.load_pem_public_key(open('developer_ed25519_pub.pem', 'rb').read())
pub.verify(open('SHA256SUMS.sig', 'rb').read(), open('SHA256SUMS', 'rb').read())
print('Manifest signature valid')
```
