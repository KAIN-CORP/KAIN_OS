# Large Fixture Directory (> 50 MB)

This directory holds generated large-file fixtures (> 50 MB) used by KAIN Files
streaming, hashing, indexing, and memory-bound tests.

To regenerate all fixtures including the > 50 MB dataset:

```bash
python tests/fixtures/files/generate_corpus.py
```

The large binary/CSV payload is ignored via `tests/fixtures/files/large/.gitignore`
so git history stays compact while `MANIFEST.json` records its expected
byte size and SHA-256 checksum for verification.
