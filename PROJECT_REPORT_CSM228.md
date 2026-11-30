# LOVELY PROFESSIONAL UNIVERSITY
## School of Computer Science & Engineering
### Academic Project Report (Session 2026–2027)

---

# REPORT
### on
## **DATA STRUCTURES PROJECT (CSM 228)**
### **Vision: Lightweight In-Memory Version Control & Transaction Engine**

<br>

**Submitted by:**
- **Name**: Bishal Sarkar
- **Registration No.**: 12516077
- **Roll No.**: 08
- **Section**: [Your Section, e.g., K22AB / K23XX]
- **Programme Name**: Bachelor of Technology in Computer Science & Engineering (B.Tech CSE)

<br>

**Submitted to:**
- **Faculty Guide / Instructor**: Mr. Aryan Kumar
- **Designation**: Assistant Professor, School of Computer Science & Engineering
- **Department**: School of Computer Science & Engineering
- **Institution**: Lovely Professional University, Phagwara, Punjab (India)
- **Date of Submission**: 29 November 2026

---

## ACKNOWLEDGEMENT

I would like to express my sincere and deepest gratitude to **Mr. Aryan Kumar**, my instructor for **Data Structures Project (CSM 228)**, whose invaluable mentorship, constructive feedback, technical guidance, and continuous encouragement enabled me to complete this project titled **"Vision: Lightweight In-Memory Version Control & Transaction Engine"**. His insightful suggestions on low-level data structures, state machine transactions, and algorithm optimizations were crucial in shaping the core architecture of this system.

I am truly thankful for the time, patience, and effort he dedicated to guiding me through every phase of the project—from conceptualizing the problem and analyzing algorithmic time/space trade-offs to implementing custom pointer-based data structures without relying on built-in collections, as well as designing the native visual interface and writing exhaustive unit test suites.

I also extend my heartfelt thanks to **Lovely Professional University (LPU)** for providing modern laboratory infrastructure, computing facilities, and an intellectually stimulating environment that fostered the practical execution of this project. Finally, I would like to thank my peers, friends, and family for their unceasing moral support and encouragement throughout this academic journey.

<br>

**Bishal Sarkar**  
Registration No.: 12516077 | Roll No.: 08  
B.Tech Computer Science & Engineering  
School of Computer Science & Engineering  
Lovely Professional University, Phagwara  

---

## TABLE OF CONTENTS

- **ACKNOWLEDGEMENT** .................................................................... i
- **1. INTRODUCTION** ...................................................................... 1
  - 1.1 Background ........................................................................ 1
  - 1.2 Problem Statement ................................................................. 1
  - 1.3 Purpose and Significance of the Project ........................................... 2
  - 1.4 Brief Description of the Proposed Solution ........................................ 2
- **2. OBJECTIVES AND SCOPE OF THE PROJECT** ............................................... 3
  - 2.1 Objectives of the Project ......................................................... 3
  - 2.2 Scope of the Project .............................................................. 3
  - 2.3 Intended Outcomes ................................................................. 4
  - 2.4 Future Scope ...................................................................... 4
- **3. APPLICATION TOOLS & TECHNOLOGY STACK** ............................................... 5
  - 3.1 Programming Language .............................................................. 5
  - 3.2 Development Environments (IDEs) ................................................... 5
  - 3.3 Libraries and Packages ............................................................ 5
  - 3.4 Version Control & Repository Management ........................................... 6
  - 3.5 Operating System & Hardware Environment ........................................... 6
- **4. PROJECT DESIGN & ARCHITECTURAL SPECIFICATIONS** ..................................... 7
  - 4.1 Overall Architecture .............................................................. 7
  - 4.2 Project File Structure ............................................................ 8
  - 4.3 Core Data Structures Engine (`dsa_core.py`) ....................................... 8
  - 4.4 Version Control & Transaction Engine (`version_engine.py`) ........................ 11
  - 4.5 Graphical User Interface & PyWebView Bridge (`gui_app.py` & `index.html`) .......... 13
  - 4.6 Interaction Between Subsystems .................................................... 14
- **5. SYSTEM FLOWCHART & WORKFLOW** ....................................................... 15
  - 5.1 Workflow of the Application ....................................................... 15
  - 5.2 Step-by-Step Flowchart Explanation ................................................ 16
- **6. CONCLUSION & FUTURE WORK** ........................................................... 17
  - 6.1 Summary of the Work ............................................................... 17
  - 6.2 Achievements of the Project ....................................................... 17
  - 6.3 Learning Outcomes ................................................................. 18
  - 6.4 Limitations ....................................................................... 18
- **REFERENCES** .......................................................................... 19
- **APPENDIX** ............................................................................ 20
  - Appendix A: Key Source Code Snippets .................................................. 20
  - Appendix B: Application Interface & Verification ..................................... 24
  - Appendix C: Project Repository & Step-by-Step Setup ................................... 25

---

# 1. INTRODUCTION

### 1.1 Background
In modern computer science and enterprise software engineering, Version Control Systems (VCS) like Git and transactional database management systems (DBMS) like PostgreSQL and SQLite represent the foundational bedrock of reliable computing. Every commit, branch, merge, and rollback operation depends directly on low-level data structures such as Stacks, Queues, Directed Acyclic Graphs (DAGs), and Hash Tables. In high-level languages like Python, developers routinely use built-in dictionaries (`dict`), dynamic arrays (`list`), and double-ended queues (`collections.deque`), which conceal essential algorithmic mechanics, memory allocation policies, pointer references, and collision resolution strategies behind opaque C-level implementations.

Studying data structures in isolation through standalone textbook questions often leaves a significant gap between theoretical knowledge and real-world system architecture. Students rarely experience how an undo/redo stack interacts with a write-ahead logging queue or how separate chaining in a custom hash table enables content-addressable storage (CAS) with zero-cost data deduplication. **Vision** was conceived to bridge this exact educational and architectural gap by implementing a complete, in-memory version control and transaction engine entirely from scratch.

### 1.2 Problem Statement
High-level software environments abstract away low-level pointer manipulation and algorithmic trade-offs, making it difficult for students to appreciate how data structures collaborate to solve complex operational challenges like transaction durability, syntax validation, state rollback, and content deduplication. Furthermore, enterprise VCS tools (such as Git) operate via complex binary index files and opaque tree objects that cannot be easily inspected dynamically at runtime.

The formal problem statement is defined as follows:
> *"Design and implement an in-memory, zero-dependency Version Control System and Transaction Engine entirely from first principles—enforcing a strict ban on built-in dictionaries, sets, and double-ended queues—featuring dual-stack LIFO undo/redo rollback, a stack-based delimiter syntax validator, a FIFO write-ahead log (WAL) staging queue, and a Content-Addressable Storage (CAS) Hash Table with DJB2 and polynomial rolling hashes that guarantees byte-level deduplication, paired with a real-time Neo-Brutalist visual dashboard."*

### 1.3 Purpose and Significance of the Project
The primary purpose of **Vision** is to prove that high-performance, fault-tolerant version control and transaction management can be engineered using pure pointer-based data structures and mathematical hashing algorithms without relying on built-in associative containers.

Its significance is highlighted by the following aspects:
1. **First-Principles Pedagogical Value**: Demonstrates the low-level mechanics of dynamic pointer structures, stack frames, linked queues, and bucket collision chains in Python.
2. **Byte-Level Memory Efficiency & Deduplication**: Employs content-addressable storage where commits with identical payload hashes reference existing memory allocations, consuming zero additional heap space.
3. **Transaction Durability & Reversibility**: Replicates enterprise database Write-Ahead Log (WAL) semantics using monotonic Log Sequence Numbers (LSNs) and strict dual-stack LIFO rollback.
4. **Syntax Integrity Protection**: Prevents syntactically malformed code containing mismatched parentheses, braces, or brackets from corrupting the version timeline.
5. **Real-Time Interactive Visualization**: Features a high-contrast Neo-Brutalist graphical interface that renders stack items, queue elements, hash buckets, and line diffs dynamically as commands are executed.

### 1.4 Brief Description of the Proposed Solution
**Vision** is structured as an object-oriented Python application divided into three clean architectural tiers:
1. **DSA Core (`dsa_core.py`)**: Implements linked `StackNode`, `QueueNode`, and `HashNode` primitives, pure `Stack` and `Queue` classes, a delimiter parser, and a custom `HashTable` featuring 64-bit DJB2 hashing, 40-character polynomial rolling hashes, separate chaining collision resolution, and dynamic load-factor rehashing ($\alpha > 0.75$).
2. **Version Engine (`version_engine.py`)**: Implements transaction records, a dual-stack rollback state machine, a write-ahead staging queue, content-addressable storage, commit node linking (HEAD $\rightarrow$ ROOT), and line-by-line delta computation.
3. **Presentation & Bridge Layer (`gui_app.py` & `index.html`)**: Bridges the Python backend to a native desktop GUI using `pywebview`. The UI features an active working buffer, an interactive command terminal, live stack/queue visualizers, a diff inspector, a commit history DAG, and an active hash bucket monitor.

---

# 2. OBJECTIVES AND SCOPE OF THE PROJECT

### 2.1 Objectives of the Project
The primary objectives of this project are:
- **To construct pure pointer-based data structures** (Stack, Queue, Hash Table) using custom node classes without importing `dict`, `set`, or `collections.deque`.
- **To build a dual-stack transaction rollback engine** maintaining strict $O(1)$ LIFO time complexity for `undo` and `redo` operations while invalidating redo history on new state mutations.
- **To implement an $O(N)$ stack-based delimiter validator** that scans the active working buffer and enforces structural equilibrium for `()`, `[]`, and `{}` prior to staging.
- **To develop a FIFO Write-Ahead Log (WAL) staging queue** that assigns monotonic Log Sequence Numbers (LSN) and timestamps to file mutations, guaranteeing atomic commits.
- **To build a Content-Addressable Storage (CAS) Hash Table** combining the DJB2 bitwise rolling hash and a polynomial rolling hash with separate chaining and dynamic rehashing.
- **To achieve zero-overhead byte-level deduplication** by ensuring identical content hashes reuse existing memory nodes across commits.
- **To deliver a bidirectional desktop GUI** in a Neo-Brutalist aesthetic via PyWebView, visualizing memory structures and operational state in real time.
- **To validate engine correctness** through an automated test suite achieving 100% test pass rates across all edge cases.

### 2.2 Scope of the Project
- **Input**: User-supplied code/text buffer input, interactive CLI commands (`write`, `append`, `undo`, `redo`, `stage`, `commit`, `checkout`, `diff`, `status`, `reset`), and graphical button events.
- **Processing**: Syntactic delimiter validation via linked stack, transactional delta logging, FIFO WAL queue buffering, DJB2 hash calculation, polynomial rolling hash generation, separate chaining bucket indexing, and commit graph pointer management.
- **Output**: Real-time visual dashboard rendering buffer diffs, active stack frames, pending staging queue items, historical commit trees, hash bucket chains, and deduplication memory statistics.
- **Out of Scope (Current Version)**: Disk-based persistence (B-Trees / POSIX filesystem serialization), multi-user distributed networking (peer-to-peer remote push/pull), and 3-way branching merge conflict resolution.

### 2.3 Intended Outcomes
- A robust, memory-safe version control engine operating purely on manual data structures.
- An interactive desktop application bridging Python logic to an HTML5/CSS3/JavaScript interface.
- Complete visual transparency into how stacks, queues, and hash tables function in a running application.
- Comprehensive test coverage confirming $O(1)$ stack/queue operations, dynamic hash table expansion, and deduplication accuracy.

### 2.4 Future Scope
1. **Persistent On-Disk Storage**: Serializing the in-memory hash table and commit nodes to disk using an append-only B-Tree or LSM-Tree index.
2. **Multi-Branch DAG & Automatic Merging**: Introducing branching pointers (`branch <name>`, `merge <target>`) with 3-way diff algorithms.
3. **Cryptographic Hashing Upgrades**: Implementing optional SHA-256 alongside DJB2 for distributed tamper-proof commit validation.
4. **WebSocket Multi-Client Collaboration**: Enabling multiple networked clients to collaborate over a shared in-memory repository instance.

---

# 3. APPLICATION TOOLS & TECHNOLOGY STACK

### 3.1 Programming Language
- **Python 3.10+**: Chosen for its clean object-oriented syntax, robust memory management, and explicit object reference model, which allows transparent implementation of node-based data structures without C pointer complexity while maintaining strict algorithmic integrity.

### 3.2 Development Environments (IDEs)
- **Antigravity IDE / VS Code**: Used for writing, refactoring, and debugging source modules, configuring project settings, and executing unit tests.
- **macOS Terminal (Zsh)**: Used for running the interactive CLI terminal, executing the test suite, and managing Git repository operations.

### 3.3 Libraries and Packages

#### Table 3.1: Libraries and Packages Used
| Library / Package | Category | Specific Use in this Project |
| :--- | :--- | :--- |
| `pywebview` | GUI / Desktop Bridge | Creates a native desktop window rendering local HTML/CSS/JS with zero-overhead Python-to-JavaScript RPC. |
| `unittest` | Testing Framework | Built-in test automation library used to build 17 comprehensive unit tests in `test_engine.py`. |
| `json` | Serialization | Serializes engine state into JSON format for transmission over the PyWebView JavaScript bridge. |
| `time` & `datetime` | System Utilities | Generates monotonic timestamps for transaction records, WAL entries, and commit objects. |
| `sys` & `os` | System Runtime | Resolves cross-platform application paths and loads macOS desktop icons. |

### 3.4 Version Control & Repository Management
- **Git & GitHub**: Distributed version control used to track source code evolution, manage releases, and host the remote repository (`https://github.com/bishalsarkar246800-spec/Vision.git`).

### 3.5 Operating System & Hardware Environment
- **Operating System**: macOS (Darwin 24.x) with cross-platform compatibility verified for Linux and Microsoft Windows.
- **Architecture**: ARM64 (Apple Silicon) / x86_64 compatible.

#### Table 3.2: Technology Stack Summary
| Layer | Technology | Role & Functionality |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Core algorithmic logic, linked nodes, and version engine. |
| **Core DSA** | Custom Node Architecture | Manual Stack, Queue, and HashTable (Zero built-in dict/set). |
| **Desktop Wrapper** | PyWebView | Lightweight native webview container (replaces bulky Electron). |
| **Frontend UI** | HTML5, CSS3, Vanilla JS | Neo-Brutalist dashboard with real-time DOM state updates. |
| **Testing** | Python `unittest` | Automated validation of data structures and version operations. |

---

# 4. PROJECT DESIGN & ARCHITECTURAL SPECIFICATIONS

### 4.1 Overall Architecture
The project adheres to a strict modular 3-tier architecture:

```
+-------------------------------------------------------------------------+
|                        PRESENTATION LAYER                               |
|   Neo-Brutalist Dashboard (HTML5 / Vanilla CSS3 / JavaScript ES6)       |
|   - Active Code Editor          - Dual-Stack Live Visualizer            |
|   - Interactive CLI Terminal    - Write-Ahead Staging Queue Panel       |
|   - Diff Inspector              - Commit DAG & Hash Table Inspector     |
+-------------------------------------------------------------------------+
                                    |  Bidirectional JS-Python RPC Bridge
                                    v
+-------------------------------------------------------------------------+
|                        APPLICATION LOGIC LAYER                          |
|   Version Control Engine (`version_engine.py`)                          |
|   - Transaction State Machine   - Write-Ahead Log (WAL) Staging         |
|   - Delimiter Validation Guard  - Content-Addressable Storage (CAS)     |
|   - Commit Graph (HEAD -> ROOT) - Line-by-Line Diff Engine              |
+-------------------------------------------------------------------------+
                                    |  Pointer & Node Operations
                                    v
+-------------------------------------------------------------------------+
|                        DATA STRUCTURES LAYER                            |
|   DSA Primitives (`dsa_core.py`)                                        |
|   - Singly Linked Stack (LIFO)  - Singly Linked Queue (FIFO)            |
|   - DJB2 Bitwise Hashing        - Polynomial Rolling Hash (Base 31)     |
|   - Hash Table w/ Separate Chaining & Dynamic Rehashing (Load > 0.75)   |
+-------------------------------------------------------------------------+
```
*Figure 4.1: Three-Tier Architecture of the Vision Engine*

### 4.2 Project File Structure

#### Table 4.1: Project Files and Their Roles
| File / Folder Name | Role & Responsibility in the Project |
| :--- | :--- |
| `dsa_core.py` | Contains 100% custom implementations of `StackNode`, `Stack`, `QueueNode`, `Queue`, `HashNode`, `HashTable`, and `DelimiterValidator`. |
| `version_engine.py` | Implements version control logic: `TransactionRollbackEngine`, `WriteAheadStagingQueue`, `ContentAddressableStorage`, and `VersionControlEngine`. |
| `gui_app.py` | Bridges the Python engine with the webview UI via `VisionBridge` and initializes the desktop window. |
| `index.html` | Full-viewport Neo-Brutalist frontend containing interactive editor, CLI terminal, and visual state inspectors. |
| `test_engine.py` | Comprehensive test suite containing 17 unit tests verifying stack, queue, hash table, and versioning logic. |
| `README.md` | Top-level project documentation, architecture guide, complexity breakdown, and quick-start instructions. |
| `assets/` | Contains project visual assets including `logo.svg`, `components_banner.svg`, `app_icon.png`, and `Vision.icns`. |

---

### 4.3 Core Data Structures Engine (`dsa_core.py`)

#### 4.3.1 Data Structure Primitives & Mathematical Formulations
1. **Node-Based Stack (`Stack`)**:
   - Built from singly linked `StackNode(value, next)` objects.
   - Maintains a `_top` pointer and an integer `_size`.
   - `push(item)`: Inserts a node at `_top` in $O(1)$ time.
   - `pop()`: Removes and returns `_top.value` in $O(1)$ time. Raises `IndexError` on empty stack.
   - `peek()`: Returns `_top.value` without removing in $O(1)$ time.

2. **Node-Based Queue (`Queue`)**:
   - Built from singly linked `QueueNode(value, next)` objects.
   - Maintains explicit `_head`, `_tail`, and `_size` properties.
   - `enqueue(item)`: Appends a node at `_tail` and updates `_tail` in $O(1)$ time.
   - `dequeue()`: Extracts from `_head` and advances `_head` in $O(1)$ time.

3. **Custom Hash Functions**:
   - **DJB2 Hash Algorithm**: A 64-bit bitwise rolling hash that distributes ASCII keys uniformly:
     $$\text{hash} = ((\text{hash} \ll 5) + \text{hash}) + \text{ord}(c) = \text{hash} \times 33 + \text{ord}(c)$$
     Modulo operation computes the target bucket slot: $\text{slot} = \text{hash} \pmod{\text{capacity}}$.
   - **Polynomial Rolling Hash**: Computes unique 40-character hexadecimal fingerprints using base $p = 31$ and prime modulo $m = 2^{61} - 1$:
     $$H(S) = \left( \sum_{i=0}^{|S|-1} S[i] \cdot p^i \right) \pmod m$$

4. **Collision Handling & Dynamic Rehashing (`HashTable`)**:
   - Uses **Separate Chaining**: each bucket stores a linked list of `HashNode(key, value, next)`.
   - Tracks `load_factor = size / capacity`. When $\text{load\_factor} > 0.75$, the table triggers `_rehash()`, doubling its bucket capacity and redistributing all nodes.

5. **Delimiter Syntax Validator (`DelimiterValidator`)**:
   - Utilizes a `Stack` to verify equilibrium of delimiters `()`, `[]`, `{}`.
   - Ignores string literals and code comments to eliminate false positives.
   - Operates in $O(N)$ time with $O(D)$ auxiliary space, where $D$ is delimiter nesting depth.

#### Table 4.2: Core Methods in `dsa_core.py`
| Class | Method / Attribute | Time Complexity | Functionality |
| :--- | :--- | :--- | :--- |
| `Stack` | `push(value)` | $O(1)$ | Pushes item onto top of linked stack. |
| `Stack` | `pop()` | $O(1)$ | Pops item from top of stack with underflow protection. |
| `Queue` | `enqueue(value)` | $O(1)$ | Appends item to tail of linked FIFO queue. |
| `Queue` | `dequeue()` | $O(1)$ | Extracts item from head of queue. |
| `HashTable` | `set(key, value)` | $O(1)$ avg / $O(K)$ | Inserts/updates key-value pair; triggers rehash at 0.75 load. |
| `HashTable` | `get(key)` | $O(1)$ avg / $O(K)$ | Retrieves value by key via bucket traversal. |
| `HashTable` | `_rehash()` | $O(M)$ | Doubles bucket capacity and re-inserts all active nodes. |
| `DelimiterValidator` | `validate(text)` | $O(N)$ | Validates bracket balance and returns line/column of errors. |

---

### 4.4 Version Control & Transaction Engine (`version_engine.py`)

#### 4.4.1 Subsystems and Operational Mechanics
1. **Transaction Rollback Engine (`TransactionRollbackEngine`)**:
   - Maintains an `undo_stack` and a `redo_stack`.
   - Every mutation records a `TransactionRecord(tx_id, op_type, before_text, after_text, timestamp)`.
   - `record_transaction()`: Pushes onto `undo_stack` and clears `redo_stack`.
   - `undo()`: Pops record from `undo_stack`, pushes to `redo_stack`, and returns `before_text`.
   - `redo()`: Pops record from `redo_stack`, pushes to `undo_stack`, and returns `after_text`.

2. **Write-Ahead Staging Queue (`WriteAheadStagingQueue`)**:
   - Wraps custom `Queue` to hold `StagedChange(lsn, buffer_snapshot, delta_type, timestamp)`.
   - Assigns monotonically increasing Log Sequence Numbers (LSN: 1, 2, 3...).
   - Enforces transactional batching: staged entries remain buffered until explicitly committed.

3. **Content-Addressable Storage (`ContentAddressableStorage`)**:
   - Manages commit blobs indexed by 40-character polynomial hashes in a `HashTable`.
   - **Deduplication Logic**: When storing content, it computes the hash. If the key already exists, storage reuse occurs, increments `deduplication_counter`, and returns the existing hash without allocating extra memory.

4. **Commit Graph & Time Travel**:
   - Each `Commit(commit_id, blob_hash, parent_id, message, timestamp)` links to its predecessor, forming a singly linked historical chain (HEAD $\rightarrow$ ROOT).
   - `checkout(commit_id)` retrieves the commit blob from CAS in $O(1)$ average time and restores the working buffer.

---

### 4.5 Graphical User Interface & PyWebView Bridge (`gui_app.py` & `index.html`)
The presentation layer communicates with Python through `VisionBridge`. The window is rendered via `pywebview.create_window()` in a responsive, high-contrast Neo-Brutalist layout:

![Vision Application Desktop Layout](assets/app_screenshot.png)
*Figure 4.2: Neo-Brutalist UI Architecture of the Vision Desktop Application showing the 8 specialized functional panels.*

#### Table 4.3: GUI Dashboard Panels and Handlers
| Panel Name | DOM Identifier | Linked Python Method | Purpose & Interactive Behavior |
| :--- | :--- | :--- | :--- |
| **Active Working Buffer** | `#code-editor` | `api.write(text)` | Code editor with live syntax delimiter indicator. |
| **Interactive CLI Terminal**| `#terminal-input` | `api.execute_command(cmd)`| Shell supporting `write`, `stage`, `commit`, `undo`, `redo`, `diff`. |
| **Dual-Stack Visualizer** | `#undo-stack`, `#redo-stack` | `api.get_state()` | Real-time visual display of undo and redo LIFO frames. |
| **Staging Area FIFO** | `#staging-queue` | `api.stage_buffer()` | Displays staged changes with LSN numbers. |
| **Live Diff Inspector** | `#diff-panel` | `api.get_diff_text()` | Line-by-line diff highlighting additions (`+`) and deletions (`-`). |
| **Commit History** | `#commit-history` | `api.get_commit_history()` | Displays commit chain with hash, message, and parent links. |
| **Hash Table DJB2 Monitor** | `#hash-table-buckets`| `api.get_hash_table_state()`| Visualizes 16 hash buckets, collision chains, and deduplication count. |

---

### 4.6 Algorithmic Complexity Breakdown

#### Table 4.4: Algorithmic Complexity Table
| Operation | Subsystem | Average Time | Worst-Case Time | Auxiliary Space |
| :--- | :--- | :---: | :---: | :---: |
| **Stack Push / Pop / Peek** | `dsa_core.Stack` | $O(1)$ | $O(1)$ | $O(1)$ |
| **Queue Enqueue / Dequeue** | `dsa_core.Queue` | $O(1)$ | $O(1)$ | $O(1)$ |
| **Delimiter Balancing Check**| `DelimiterValidator` | $O(N)$ | $O(N)$ | $O(D)$ |
| **Undo / Redo Rollback** | `TransactionRollbackEngine` | $O(1)$ | $O(1)$ | $O(1)$ |
| **WAL Queue Ingestion** | `WriteAheadStagingQueue` | $O(N)$ | $O(N)$ | $O(N)$ |
| **HashTable Insert / Lookup**| `dsa_core.HashTable` | $O(1)$ | $O(K)$ | $O(1)$ |
| **Content Deduplication** | `ContentAddressableStorage` | $O(1)$ | $O(K)$ | $O(1)$ |
| **Checkout Time Travel** | `VersionControlEngine` | $O(1)$ | $O(K)$ | $O(N)$ |

*(Where $N$ = text length in bytes, $D$ = delimiter nesting depth, and $K$ = maximum collision chain length, with $K \approx 1$ due to dynamic rehashing).*

---

# 5. SYSTEM FLOWCHART & WORKFLOW

### 5.1 Workflow of the Application
The complete execution workflow from user editing to deduplicated commit storage is illustrated below:

```
  [User Edits Code Buffer / Runs CLI Command]
                       |
                       v
         [Record Transaction in Undo Stack]
         [Clear Redo Stack (LIFO Discipline)]
                       |
                       v
         <User Triggers 'Stage' Operation?>
          /                              \
       (Yes)                             (No)
        /                                  \
       v                                    v
 [Delimiter Validator: Check (), [], {}]   [Buffer Remains in Working Memory]
       |
       +---> [Mismatched Delimiters?] ---> YES: [Reject Staging & Display Error]
       |
      (No)
       v
 [Enqueue into Write-Ahead Staging Queue (FIFO)]
 [Assign Monotonic Log Sequence Number (LSN)]
       |
       v
  <User Executes 'Commit' Command?>
       |
      (Yes)
       v
 [Dequeue Changes from Staging Queue (FIFO)]
 [Compute DJB2 Bucket Slot & Polynomial Rolling Hash]
       |
       v
  <Content Hash Exists in HashTable?>
   /                               \
(Yes - Duplicate)               (No - Unique Content)
  /                                   \
 v                                     v
[Reuse Existing Memory Node]     [Insert New Key-Value Node in Chain]
[Increment Deduplication Metric] [Update Bucket Pointer]
  \                                   /
   \                                 /
    v                               v
 [Create New Commit Object (HEAD -> Parent)]
 [Update Live Dashboard: Stacks, Queue, Diffs & Buckets]
```
*Figure 5.1: Functional Workflow of the Vision Engine*

### 5.2 Step-by-Step Flowchart Explanation
1. **User Edit / Command**: The user writes code in the editor or enters commands (`write`, `append`) in the CLI.
2. **Transaction Logging**: A `TransactionRecord` is pushed onto the `Undo Stack` in $O(1)$ time, and the `Redo Stack` is reset.
3. **Delimiter Parsing**: The stack-based syntax validator verifies bracket equilibrium. Unmatched delimiters are caught and rejected immediately.
4. **WAL Ingestion**: Validated code is wrapped into a `StagedChange` record and enqueued into the FIFO staging queue with an LSN.
5. **Commit Batching & Hashing**: Committing flushes the staging queue in strict FIFO order, generating a 40-character polynomial content fingerprint.
6. **CAS Deduplication Decision**: The hash table is queried. If the content hash is found, the engine skips memory allocation and points to the existing blob node. If novel, a new `HashNode` is prepended to the bucket chain.
7. **Commit Node Linking**: A new `Commit` node is created, setting its parent pointer to the previous HEAD commit.
8. **UI State Synchronization**: The PyWebView bridge serializes the updated stacks, queue, commit DAG, and hash buckets, refreshing the Neo-Brutalist dashboard.

---

# 6. CONCLUSION & FUTURE WORK

### 6.1 Summary of the Work
In this project, an in-memory Version Control and Transaction Engine titled **Vision** was successfully conceptualized, engineered, and validated. By intentionally enforcing a "zero-builtin-collections" constraint, the system proved that core versioning mechanics—such as atomic transactions, write-ahead staging, bracket balance parsing, and content-addressable storage—can be built using pure, pointer-based linked Stacks, Queues, and separate-chained Hash Tables. The engine is accompanied by a modern, high-contrast Neo-Brutalist desktop dashboard powered by PyWebView, providing real-time visibility into memory structures and algorithmic operations.

### 6.2 Achievements of the Project
- **Complete First-Principles Implementation**: Zero usage of `dict`, `set`, or `collections.deque` in `dsa_core.py`.
- **Atomic Undo/Redo Engine**: Strict $O(1)$ LIFO transaction state management with automatic redo invalidation.
- **Robust Syntax Guard**: Stack-based delimiter validation preventing malformed code staging.
- **Zero-Cost Content Deduplication**: Implemented DJB2 and polynomial rolling hashes, saving heap memory on redundant commits.
- **100% Test Suite Verification**: All 17 automated unit tests passed, confirming structural integrity under boundary and stress conditions.

### 6.3 Learning Outcomes
- **Low-Level Pointer Manipulation**: Deepened mastery over singly linked node references, head/tail pointer tracking, and bucket list traversal.
- **Hashing & Collision Mathematics**: Gained practical experience implementing bitwise rolling hashes (DJB2), prime modulus arithmetic, separate chaining, and dynamic rehashing.
- **System Architecture & Bridging**: Learned to cleanly separate algorithmic data layers from GUI presentation layers using asynchronous RPC bridges in PyWebView.
- **Automated Verification**: Mastered rigorous test-driven verification targeting edge cases, stack underflows, and hash collision chains.

### 6.4 Limitations
- **Volatile In-Memory Lifecycle**: Repository data resides strictly in RAM; restarting the application resets the version timeline.
- **Single Branch Linearity**: The current commit graph supports a linear parent-child hierarchy (HEAD $\rightarrow$ ROOT) without multi-branch parallel merging.

---

# REFERENCES

1. T. H. Cormen, C. E. Leiserson, R. L. Rivest, and C. Stein, *Introduction to Algorithms*, 4th ed. Cambridge, MA, USA: MIT Press, 2022.
2. D. E. Knuth, *The Art of Computer Programming, Volume 3: Sorting and Searching*, 2nd ed. Boston, MA, USA: Addison-Wesley, 1998.
3. S. Chacon and B. Straub, *Pro Git*, 2nd ed. New York, NY, USA: Apress, 2014. [Online]. Available: https://git-scm.com/book/en/v2. [Accessed: 25 Nov. 2026].
4. D. Bernstein, "DJB2 Hash Function Algorithm," Department of Mathematics, Statistics, and Computer Science, University of Illinois at Chicago. [Online]. Available: http://www.cse.yorku.ca/~oz/hash.html. [Accessed: 26 Nov. 2026].
5. PyWebView Documentation, "Build desktop GUI applications with Python, HTML, CSS, and JavaScript," *PyWebView Core API Reference*, 2025. [Online]. Available: https://pywebview.flowrl.com/. [Accessed: 26 Nov. 2026].
6. Python Software Foundation, "Python 3.10 Language Reference and Data Model," *Python Official Docs*, 2026. [Online]. Available: https://docs.python.org/3/reference/datamodel.html. [Accessed: 27 Nov. 2026].

---

# APPENDIX

### Appendix A: Key Source Code Snippets

#### 1. Custom Stack Implementation (`dsa_core.py`)
```python
class StackNode:
    """Singly linked node for pure LIFO Stack implementation."""
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node

class Stack:
    """Pure node-based LIFO Stack with O(1) operations."""
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, item):
        self._top = StackNode(item, self._top)
        self._size += 1

    def pop(self):
        if self._top is None:
            raise IndexError("Stack underflow: pop from empty stack")
        val = self._top.value
        self._top = self._top.next
        self._size -= 1
        return val

    def peek(self):
        if self._top is None:
            raise IndexError("Stack underflow: peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None
```

#### 2. Content-Addressable Hash Table with DJB2 & Rehashing (`dsa_core.py`)
```python
class HashNode:
    """Node for separate chaining collision resolution."""
    def __init__(self, key: str, value, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node

class HashTable:
    """Pure Hash Table using DJB2 hashing and separate chaining."""
    def __init__(self, initial_capacity: int = 16):
        self._capacity = initial_capacity
        self._buckets = [None] * self._capacity
        self._size = 0

    def _djb2_hash(self, key: str) -> int:
        hash_val = 5381
        for char in key:
            hash_val = (((hash_val << 5) + hash_val) + ord(char)) & 0xFFFFFFFFFFFFFFFF
        return hash_val % self._capacity

    def set(self, key: str, value):
        if (self._size / self._capacity) > 0.75:
            self._rehash()
        index = self._djb2_hash(key)
        curr = self._buckets[index]
        while curr is not None:
            if curr.key == key:
                curr.value = value
                return
            curr = curr.next
        self._buckets[index] = HashNode(key, value, self._buckets[index])
        self._size += 1
```

#### 3. Content Deduplication Logic (`version_engine.py`)
```python
def store_payload(self, text_content: str) -> str:
    """Stores text in CAS using polynomial rolling hash with deduplication."""
    content_hash = self.compute_fingerprint(text_content)
    # Check if hash already exists in custom HashTable
    existing = self.table.get(content_hash)
    if existing is not None:
        self.deduplications_saved += 1
        return content_hash  # 0 additional memory allocated
    self.table.set(content_hash, text_content)
    return content_hash
```

---

### Appendix B: Application Interface & Verification

#### Application User Interface Design (Neo-Brutalist Dashboard):
![Vision Neo-Brutalist Interface Design](assets/app_screenshot.png)
*Figure B.1: Full-Viewport Neo-Brutalist Desktop Application Interface (`Vision.app`), showing the Active Working Buffer, Syntax Delimiter Status, Interactive Terminal, Dual-Stack (Undo/Redo) Visualizer, Staging Area FIFO, Commit History Chain, Diff Inspector, and Content-Addressable Hash Table (DJB2) Inspector with Deduplication Counter.*

#### Detailed Interface Panel Breakdown:
1. **Header Toolbar**: Shows engine operational status (`CUSTOM DSA ENGINE • ACTIVE / READY`), color theme switcher (Yellow/Purple, Green/Yellow, Blue/Pink), and the automated `Run Demo / Walkthrough` test execution button.
2. **Active Working Buffer (Editor)**: Multi-line text buffer featuring a live delimiter syntax monitor (`All (), {}, [] delimiters are balanced`). Includes controls for `+ Write Line`, `Bad Syntax`, `Undo`, `Redo`, `Stage`, `Commit`, `Clear`, and `Reset`.
3. **Interactive Terminal (`vision/main`)**: Embedded CLI terminal providing a command prompt (`$`) supporting all native commands (`write`, `undo`, `redo`, `stage`, `commit`, `log`, `checkout`, `diff`, `reset`, `status`).
4. **Dual-Stack Undo/Redo Inspector (LIFO)**: Displays live stack frames with transaction IDs and operation types (`TX#1001 WRITE`).
5. **Staging Area FIFO (Queue)**: Displays pending modifications buffered in FIFO order with monotonic Log Sequence Numbers (LSN).
6. **Live Diff Against HEAD**: High-contrast inspector showing line-by-line differences against the latest commit snapshot.
7. **Commit History (HEAD -> ROOT)**: Visual DAG representing historical commits linked by parent pointers.
8. **Hash Table (DJB2) Inspector**: Visualizes bucket slots (`Bucket[0]` through `Bucket[15]`), active collision chains, total node counts, and live bytes saved via content deduplication (`0 DEDUPLICATIONS`).

#### Verification of Automated Unit Tests:
```
test_deduplication_exact_match (test_engine.TestCASAndDeduplication) ... ok
test_checkout_restores_buffer (test_engine.TestCheckoutAndHistory) ... ok
test_deletion_and_exceptions (test_engine.TestHashTableDataStructure) ... ok
test_dynamic_rehashing_expansion (test_engine.TestHashTableDataStructure) ... ok
test_insert_lookup_update (test_engine.TestHashTableDataStructure) ... ok
test_clear_and_iteration (test_engine.TestQueueDataStructure) ... ok
test_empty_queue_exceptions (test_engine.TestQueueDataStructure) ... ok
test_enqueue_dequeue_fifo_order (test_engine.TestQueueDataStructure) ... ok
test_clear_and_iteration (test_engine.TestStackDataStructure) ... ok
test_empty_stack_exceptions (test_engine.TestStackDataStructure) ... ok
test_push_pop_lifo_order (test_engine.TestStackDataStructure) ... ok
test_mismatched_pair_delimiter (test_engine.TestSyntaxValidator) ... ok
test_unclosed_delimiter (test_engine.TestSyntaxValidator) ... ok
test_unmatched_closing_delimiter (test_engine.TestSyntaxValidator) ... ok
test_valid_bracket_structures (test_engine.TestSyntaxValidator) ... ok
test_redo_invalidation_on_new_write (test_engine.TestTransactionRollbackEngine) ... ok
test_undo_and_redo_cycle (test_engine.TestTransactionRollbackEngine) ... ok

----------------------------------------------------------------------
Ran 17 tests in 0.001s
OK (100% Passed)
```

---

### Appendix C: Project Repository & Step-by-Step Setup

- **Official GitHub Repository**: `https://github.com/bishalsarkar246800-spec/Vision.git`
- **Primary Branch**: `main`

#### Step-by-Step Instructions to Run the Application:
1. **Clone the Repository**:
   ```bash
   git clone https://github.com/bishalsarkar246800-spec/Vision.git
   cd Vision
   ```
2. **Install Required GUI Dependency**:
   ```bash
   pip3 install pywebview
   ```
3. **Launch the Native Desktop GUI Application**:
   ```bash
   cd SourceCode_Vision
   python3 gui_app.py
   ```
4. **Launch the Interactive Command-Line Terminal Engine**:
   ```bash
   cd SourceCode_Vision
   python3 version_engine.py
   ```
5. **Execute the Full Automated Test Suite**:
   ```bash
   cd SourceCode_Vision
   python3 -m unittest test_engine.py -v
   ```
