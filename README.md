<div align="center">

<img src="assets/logo.svg" height="115" alt="Vision Logo" />

# Vision

**In-Memory Version Control & Transaction Engine built from scratch in Python.**  
*Zero built-in `dict`, `set`, or `deque` — custom Stack, Queue & HashTable with WAL, SHA-256 CAS, 3-Way Merge, and a Native Neo-Brutalist Desktop GUI.*

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![DSA](https://img.shields.io/badge/DSA-100%25%20From%20Scratch-8B5CF6?style=flat)](#tech-stack--architecture)
[![Version](https://img.shields.io/badge/Release-v1.5.0-10B981?style=flat)](#)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey?style=flat)](#getting-started--local-setup)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=flat)](#)

</div>

---

## Overview & Key Features

**Vision** is a high-performance versioning and transaction engine inspired by Git's internals and database write-ahead logging. Every core data structure (`Stack`, `Queue`, `HashTable`) is engineered from first principles without Python's built-in `dict`, `set`, or `collections.deque`.

- **100% Custom Low-Level Data Structures (`dsa_core.py`):**
  - **LIFO Node-Based `Stack`:** Powers transaction rollback/undo-redo and balanced syntax/delimiter validation (`SyntaxValidator`).
  - **FIFO Linked `Queue`:** Implements the Write-Ahead Log (WAL) staging pipeline.
  - **Separate-Chaining `HashTable`:** Content-Addressable Storage (CAS) with Polynomial Rolling Hash, DJB2, dynamic rehashing, and live collision telemetry.
- **Cryptographic Integrity & Deduplication (`v1.5.0`):** Byte-level blob deduplication with optional FIPS 180-4 SHA-256 hashing mode and CAS integrity verification.
- **DAG Branching & 3-Way Merge (`v1.4.0`):** Commit graph traversal, Lowest Common Ancestor (LCA) merge-base detection, 3-way line merge, and interactive conflict resolution.
- **Persistent Vault & GitHub Sync:** Atomic disk snapshots with workspace auto-restore (`disk_store.py`) and GitHub OAuth Device Flow + Keychain sync (`github_sync.py`).
- **Native Desktop GUI (`gui_app.py`):** Neo-Brutalist HTML/CSS/JS interface wrapped in **PyWebView**, supporting light/dark mode and standalone `.app` / `.dmg` / Windows packaging.

---

## Tech Stack & Architecture

| Module | Responsibility |
| :--- | :--- |
| **`dsa_core.py`** | Zero-dependency `Stack`, `Queue`, `HashTable`, hashing functions, and `SyntaxValidator` |
| **`version_engine.py`** | In-memory VCS engine: WAL staging, CAS deduplication, commits, branching, LCA 3-way merge |
| **`disk_store.py`** | Atomic disk snapshots, auto-save vault, and workspace restore |
| **`github_sync.py`** | GitHub OAuth Device Flow, Keychain token vault, and remote sync |
| **`gui_app.py` + `index.html`** | PyWebView desktop bridge + Neo-Brutalist interactive UI |
| **`test_engine.py`** | Comprehensive `unittest` suite verifying all DSA & VCS invariants |

---

## Project Structure

```text
Vision/
├── .github/workflows/
│   └── build-windows.yml        # Automated Windows build pipeline
├── assets/                      # App icons (.icns, .ico, .png), logo.svg, screenshots
├── SourceCode_Vision/           # Packaged standalone source snapshot
├── dsa_core.py                  # Custom Stack, Queue, HashTable, SyntaxValidator
├── version_engine.py            # Core VCS, WAL, CAS, and 3-way merge engine
├── disk_store.py                # Persistent atomic snapshot storage
├── github_sync.py               # GitHub OAuth Device Flow & remote sync
├── gui_app.py                   # PyWebView desktop wrapper (v1.5.0)
├── index.html                   # Neo-Brutalist desktop frontend
├── test_engine.py               # Exhaustive unittest verification suite
├── build_mac.sh                 # PyInstaller macOS .app / .dmg builder
└── package_appstore.sh          # App Store packaging helper
```

---

## Getting Started / Local Setup

### Prerequisites
- **Python 3.10+**
- `pywebview` (and `pyinstaller` if building native `.app` bundles)

### Clone, Test & Run

```bash
git clone https://github.com/bishalsarkar246800-spec/Vision.git
cd Vision

# Run the core DSA & version engine unit tests (zero external dependencies)
python3 -m unittest test_engine.py -v

# Install PyWebView and launch the desktop GUI
pip install pywebview certifi
python3 gui_app.py
```

### Build macOS `.app` / `.dmg`

```bash
pip install pyinstaller
bash build_mac.sh 1.5.0
```

---

## Author

**Bishal Sarkar**  
GitHub: [@bishalsarkar246800-spec](https://github.com/bishalsarkar246800-spec)
