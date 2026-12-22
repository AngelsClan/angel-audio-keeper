# Release checklist

1. Run python -B -m unittest discover -s tests -v in an isolated checkout.
2. Run python -B build.py and python -B build_portable.py. Check each package manifest and SHA-256 file.
3. Test the Windows package with the stated NVDA version and verify the add-on log after restart. Test the Linda edition separately with a disposable output, including preview expiry, stop and restart.
4. Use a Python 2.7 environment to run tests/classic_smoke.py with the path to the classic ZIP. Describe the limits of simulated testing.
5. Inspect the complete staged diff and archives for private information, generated settings, recordings and unrelated experimental changes.
6. Publish the three packages and their matching checksum files. Verify the published sizes and hashes.
