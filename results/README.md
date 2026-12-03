- `raw_results.tar.xz`: raw model outputs (99 files).
- `extra_results.tar.xz`: nine older result files from earlier versions of the method (`.bak`) and the tracker training data.
- Unpack both: `bash scripts/unpack_results.sh` (about 400 MB). `raw_results.sha256` checks the downloads.
- `verified_numbers.md` is made from these by `scripts/check_claims.py`.

Not here on purpose: the private annotation labels and answer keys, and personal notes.
