# Notes on the sidecar-2 oracle

- Schema version 3 (B4a) made 3 the current version. The `newer` case wrote 3 as a newer recorded version; it now writes
  4 (in `cases.json`), and the expected `schemaVersion` of its status step became 4. Nothing else changed.
- Schema version 4 (C4b-1) made 4 the current version. The `newer` case now writes 5, and the expected `schemaVersion` of its status step became 5. Nothing else changed.
