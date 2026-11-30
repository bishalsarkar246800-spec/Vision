<p align="center">
  <img alt="Vision Logo" src="SourceCode_Vision/assets/logo.svg" height="130" />
  <h1 align="center">Vision</h1>
  <p align="center"><b>Lightweight In-Memory Version Control &amp; Transaction Engine</b></p>
  <p align="center">A high-performance versioning system featuring write-ahead logging, content-addressable storage, and byte-level deduplication — engineered completely from scratch without built-in dictionaries, sets, or queues.</p>
</p>

---

<div align="center">

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey?style=flat&logo=apple&logoColor=white)](#)
[![Data Structures](https://img.shields.io/badge/DSA-100%25%20From%20Scratch-8B5CF6?style=flat)](#)
[![Zero Built-in Collections](https://img.shields.io/badge/Dependencies-Zero%20Builtin%20Dict%2FSet-10B981?style=flat)](#)
[![Tests](https://img.shields.io/badge/Unit%20Tests-17%20Passed%20(100%25)-06B6D4?style=flat)](#)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=flat)](#)
[![Download Vision.dmg](https://img.shields.io/badge/Download-macOS%20Installer%20(.dmg)-000000?style=flat&logo=apple&logoColor=white)](https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.1.0/Vision-macOS-Installer.dmg)
[![Download Windows .exe](https://img.shields.io/badge/Download-Windows%20Build%20(.zip)-0078D6?style=flat&logo=windows&logoColor=white)](https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.1.0/Vision-Windows-x64.zip)

</div>

---

# ⚡ _Core Architecture & DSA Primitives_

<div align="center">

<img src="SourceCode_Vision/assets/components_banner.svg" alt="Vision Core DSA Subsystems" width="900" />

</div>

---

## Overview

**Vision** is a standalone version control system designed to demonstrate low-level computer science fundamentals. Operating entirely in memory, it enforces strict algorithmic constraints:

* **Zero Standard Collections**: Absolutely no `dict`, `set`, or `collections.deque` are utilized in the core engine.
* **Pure Pointer-Based Structures**: Stacks and Queues are built using singly linked nodes with atomic pointer manipulations.
* **Content-Addressable Storage (CAS)**: Text snapshots are indexed via a custom Hash Table combining DJB2 and polynomial rolling hashes with separate chaining.
* **Automated Deduplication**: Commits containing duplicate file contents reuse existing memory nodes, achieving zero additional memory overhead.
* **Dual Interface**: Includes both an interactive command-line terminal and a native desktop GUI styled in a Neo-Brutalist aesthetic.

---

## Low-Level Data Structures

### 1. Dual-Stack Transaction Rollback (`dsa_core.Stack`)
* **LIFO Node Architecture**: Implemented with linked `StackNode` elements for strict $O(1)$ operations (`push`, `pop`, `peek`).
* **Transactional State Machine**: Maintains dedicated `undo_stack` and `redo_stack` structures. Every buffer mutation produces a `TransactionRecord` tracking before-and-after states.
* **Delimiter Validator**: Employs stack-based bracket pairing to verify `()`, `[]`, and `{}` equilibrium before any save or stage operation is permitted.

### 2. Write-Ahead Staging Queue (`dsa_core.Queue`)
* **FIFO Linked Queue**: Built with dedicated head and tail pointers for $O(1)$ `enqueue` and `dequeue`.
* **Database WAL Semantics**: Buffers uncommitted file modifications as `StagedChange` records, each labeled with a monotonic Log Sequence Number (LSN) before batch committing.

### 3. Content-Addressable Hash Table (`dsa_core.HashTable`)
* **Custom Hash Functions**:
  * **DJB2**: 64-bit bitwise rolling hash (`hash = ((hash << 5) + hash) + char_code`).
  * **Polynomial Rolling Hash**: Prime base modulo arithmetic to generate unique 40-character hexadecimal content fingerprints.
* **Separate Chaining Collision Resolution**: Bucket array handles collisions through singly linked `HashNode` lists.
* **Dynamic Rehashing**: Automatically doubles capacity and rehashes active nodes when the load factor exceeds 0.75.

---

## Algorithmic Complexity

| Operation | Component | Average Time | Worst-Case Time | Space Complexity |
| :--- | :--- | :---: | :---: | :---: |
| **Stack Push / Pop** | Node-Based Stack | $O(1)$ | $O(1)$ | $O(1)$ |
| **Queue Enqueue / Dequeue** | Linked Queue | $O(1)$ | $O(1)$ | $O(1)$ |
| **Delimiter Validation** | Syntax Stack Parser | $O(N)$ | $O(N)$ | $O(D)$ |
| **Undo / Redo Cycle** | Dual-Stack Rollback | $O(1)$ | $O(1)$ | $O(1)$ |
| **WAL Staging** | Queue Ingestion | $O(N)$ | $O(N)$ | $O(N)$ |
| **HashTable Insert / Get** | Separate Chaining | $O(1)$ | $O(K)$ | $O(1)$ |
| **Content Deduplication** | Fingerprint CAS Check | $O(1)$ | $O(K)$ | $O(1)$ |
| **Checkout Time Travel** | CAS Node Retrieval | $O(1)$ | $O(K)$ | $O(N)$ |

*(Where $N$ is text size in bytes, $D$ is delimiter nesting depth, and $K$ is maximum hash bucket collision chain length with $K \approx 1$.)*

---

---

## 📥 Direct Download (macOS Desktop App)

You can download and run Vision directly on macOS without installing any dependencies:

| Download Asset | Format | Instructions |
| :--- | :---: | :--- |
| [**Vision-macOS-Installer.dmg**](https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.1.0/Vision-macOS-Installer.dmg) | `.dmg` (17 MB) | Open disk image and drag **Vision** into `/Applications`. |
| [**Vision-macOS-v1.1.0.zip**](https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.1.0/Vision-macOS-v1.1.0.zip) | `.zip` (17 MB) | Unzip and double-click `Vision.app` to launch directly. |
| [**Vision-Windows-x64.zip**](https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.1.0/Vision-Windows-x64.zip) | `.zip` / `.exe` | Windows 64-bit standalone executable. Unzip and run `Vision.exe`. |

*(All standalone releases and checksums are available on the [GitHub Releases Page](https://github.com/bishalsarkar246800-spec/Vision/releases)).*

---

## Getting Started

### Prerequisites
* Python 3.10 or later
* macOS, Linux, or Windows

### Running the Native Desktop App
```bash
cd SourceCode_Vision && python3 gui_app.py
```
*(Or launch the compiled standalone bundle `Vision.app` on macOS).*

### Running the Interactive CLI Terminal
```bash
cd SourceCode_Vision && python3 version_engine.py
```

### Running the Comprehensive Test Suite
```bash
cd SourceCode_Vision && python3 -m unittest test_engine.py -v
```

---

## Interactive Command Reference

| Command | Action |
| :--- | :--- |
| `write <text>` | Overwrites active buffer and pushes transaction to undo stack |
| `append <text>` | Appends text to buffer with delta calculation |
| `undo` | Pops last action from undo stack and restores previous buffer |
| `redo` | Reapplies rolled-back action from redo stack |
| `stage` | Validates delimiter syntax and enqueues to Write-Ahead Log |
| `commit <msg>` | Batches staged WAL queue into Content-Addressable Storage |
| `log` | Displays commit timeline with parent links and deduplication badges |
| `checkout <hash>` | Restores working buffer to a historical commit snapshot |
| `diff` | Shows line-by-line differences against latest HEAD commit |
| `status` | Refreshes multi-panel dashboard and memory metrics |
| `demo` | Executes automated end-to-end simulation of all DSA features |
| `exit` | Quits the engine |

---

## Project Structure

```
Vision/
├── dsa_core.py          # Pure Stack, Queue, HashNode, and HashTable implementations
├── version_engine.py    # Transaction rollback, WAL, CAS, and commit graph engine
├── gui_app.py           # Native desktop application bridge (PyWebView)
├── index.html           # Full-viewport Neo-Brutalist dashboard UI
├── test_engine.py       # Exhaustive unit test suite (17 tests)
└── assets/
    ├── logo.svg               # Vision project mark
    └── components_banner.svg  # Subsystems architecture banner
```

---

## License

This project is licensed under the MIT License.

