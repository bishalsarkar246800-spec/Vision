# VISION :: Version Control & Transaction Engine
## Presentation Script & Speaker Notes (Viva / Demo / Evaluation)

---

### Slide 1: Title & Hook
- **Slide Title**: Vision: In-Memory Version Control & Transaction Engine
- **Subtitle**: Demonstrating Low-Level Data Structures & Algorithms from First Principles
- **Presenter**: [Your Name / Team]
- **Duration**: ~45-60 seconds

#### What to Say (Script):
> "Good morning/afternoon everyone. Today, I am excited to present **Vision**, a lightweight, in-memory Version Control and Transaction Engine engineered entirely from scratch.
> 
> When developers use tools like Git or relational database engines like SQLite, fundamental Data Structures like Stacks, Queues, and Hash Tables operate quietly under the hood. In high-level Python, we often take built-in dictionaries, sets, and lists for granted. 
> 
> With **Vision**, our objective was to break open the black box: we built a fully functional version control engine with zero built-in dictionaries or sets, relying 100% on pure node-based DSA, coupled with a real-time Neo-Brutalist visual dashboard."

---

### Slide 2: Problem Statement & Motivation
- **Slide Title**: Why Build a VCS from Scratch?
- **Duration**: ~1 minute

#### What to Say (Script):
> "Most students and developers learn Data Structures in isolation—solving isolated LeetCode problems without seeing how they connect to real systems.
> 
> At the same time, tools like Git are viewed as mystical or complex because people don't realize Git is fundamentally a **Directed Acyclic Graph (DAG) + a Content-Addressable Key-Value Store**.
> 
> We asked three core questions:
> 1. *Can we build a real transaction rollback engine using only linked Stacks?*
> 2. *Can we model a database Write-Ahead Log (WAL) for atomic staging using a FIFO Queue?*
> 3. *Can we achieve byte-level content deduplication using pure manual hashing with separate chaining?*
> 
> Vision answers 'Yes' to all three, providing both a command-line engine and an interactive visual dashboard for visual verification."

---

### Slide 3: Technical Architecture & Core Constraints
- **Slide Title**: System Architecture & The "Zero-Builtin" Constraint
- **Duration**: ~1 minute 15 seconds

#### What to Say (Script):
> "Let’s look at the foundational constraint of this project: **Zero Standard Collections**.
> 
> In our core engine (`dsa_core.py`), you will not find `dict`, `set`, or `collections.deque`. 
> - Every stack node is a singly linked pointer structure.
> - Every queue element maintains explicit head and tail pointers.
> - Every hash table bucket is an array of singly linked collision chains.
> 
> The system is architected into three primary tiers:
> 1. **DSA Core Layer**: Pure pointer data structures, hashing algorithms (DJB2 & Polynomial Rolling Hash), and delimiter syntax validation.
> 2. **Version Engine Layer**: Dual-stack transaction rollback, write-ahead log staging, and content-addressable storage.
> 3. **Presentation & Interactivity Layer**: A bidirectional PyWebView bridge driving a Neo-Brutalist UI with live visualization of stacks, queues, hash buckets, and diffs."

---

### Slide 4: Deep Dive 1 — Dual-Stack Transaction Rollback & Syntax Balancing
- **Slide Title**: Component 1: Dual-Stack LIFO & Delimiter Parsing
- **Duration**: ~1 minute 15 seconds

#### What to Say (Script):
> "The first subsystem is our **Dual-Stack Transaction Engine**.
> 
> Whenever a user modifies the working buffer, we record a `TransactionRecord` tracking the operation delta and push it onto the `Undo Stack` in $O(1)$ time. If the user triggers an `undo`, we pop from the Undo Stack, reverse the delta, and push it to the `Redo Stack`. If new edits are typed, the Redo stack clears automatically—mirroring enterprise text editors.
> 
> Furthermore, we implemented a **Stack-based Delimiter Validator**. Before any code is allowed to enter the staging area, our syntax validator sweeps the buffer in $O(N)$ time with $O(D)$ space. If parentheses, brackets, or braces are unbalanced, staging is rejected with exact line and column feedback. This guarantees corrupted code never enters the version timeline."

---

### Slide 5: Deep Dive 2 — Write-Ahead Staging Queue (FIFO)
- **Slide Title**: Component 2: Write-Ahead Log (WAL) Staging
- **Duration**: ~1 minute

#### What to Say (Script):
> "The second subsystem is the **Write-Ahead Staging Queue**.
> 
> In production databases like PostgreSQL, changes are written sequentially to a Write-Ahead Log before committing to permanent storage to ensure atomicity and durability.
> 
> In Vision, staging doesn't immediately mutate the repository timeline. Instead, uncommitted modifications are enqueued into a strict FIFO linked queue. Each change is assigned a monotonic Log Sequence Number (LSN) with a timestamp. 
> 
> When the user runs `commit`, the engine dequeues all staged operations in strict FIFO order, batches them into an atomic transaction, and commits them to our Content-Addressable Storage."

---

### Slide 6: Deep Dive 3 — Content-Addressable Storage (CAS) & Deduplication
- **Slide Title**: Component 3: Custom Hash Table, DJB2 & Polynomial Rolling Hash
- **Duration**: ~1 minute 30 seconds

#### What to Say (Script):
> "The heart of Git's efficiency is Content-Addressable Storage. We recreated this from scratch.
> 
> Instead of using Python’s built-in dictionary, we built our own **HashTable** using **Separate Chaining**:
> - We implement the classic **DJB2** bitwise rolling hash algorithm (`hash = ((hash << 5) + hash) + char_code`) for bucket slot distribution.
> - To generate human-readable, collision-resistant 40-character fingerprints, we use a **Polynomial Rolling Hash** using prime modulus arithmetic.
> - We implemented dynamic rehashing: when the load factor exceeds 0.75, the bucket capacity automatically doubles to preserve $O(1)$ average lookup time.
> 
> **Why is this powerful? Automatic Deduplication.** If a user edits a file, commits it, reverts back to original code, and commits again, Vision hashes the content. The hash already exists in our table! The new commit simply points its reference pointer to the existing node. Zero extra bytes of memory allocated. The dashboard even increments a live 'Deduplication Saved' counter."

---

### Slide 7: Algorithmic Complexity & Benchmark Summary
- **Slide Title**: Time & Space Complexity Analysis
- **Duration**: ~45 seconds

#### What to Say (Script):
> "Here is our theoretical complexity breakdown:
> - **Stack Operations (Push/Pop/Peek)**: $O(1)$ time, $O(1)$ auxiliary space.
> - **Queue Enqueue / Dequeue**: $O(1)$ time using head and tail pointers.
> - **Syntax Balance Check**: $O(N)$ linear time where $N$ is buffer length, $O(D)$ space where $D$ is delimiter nesting depth.
> - **Hash Table Insertion & Retrieval**: $O(1)$ average time, $O(K)$ worst case where $K$ is chain length ($K \approx 1$ due to dynamic rehashing).
> - **Checkout / Time Travel**: $O(1)$ CAS retrieval to restore any historical snapshot.
> 
> Our unit test suite in `test_engine.py` covers 17 exhaustive automated tests with 100% pass rate, validating edge cases from stack underflow to hash collision chains."

---

### Slide 8: The Tech Stack & Architecture Justification
- **Slide Title**: Why This Tech Stack?
- **Duration**: ~1 minute

#### What to Say (Script):
> "Why did we choose this tech stack?
> 
> 1. **Core Language: Python 3.10+**: Python allows expressive object-oriented modeling with explicit memory references (pointers via object references), making DSA code readable and strictly verifiable.
> 2. **GUI Framework: PyWebView**: Instead of heavy frameworks like Electron (which bundle hundreds of megabytes of Chromium) or rigid legacy GUI tools like Tkinter, PyWebView provides a native platform webview window with a zero-overhead bidirectional Python-JavaScript bridge.
> 3. **Frontend: Neo-Brutalist HTML5 / CSS3 / Vanilla JS**: 
>    - High-contrast, bold borders, pastel accents make data structures immediately visible.
>    - We didn't use React or heavy UI frameworks to keep the client latency-free.
>    - Every panel updates dynamically: you can literally watch stack frames pop, queue nodes shift, and hash bucket linked lists expand in real-time."

---

### Slide 9: Live Application Walkthrough (Interactive UI)
- **Slide Title**: Live Dashboard Overview & Demonstration
- **Duration**: ~1 minute 30 seconds

#### What to Say (Script):
> *(Referring to the UI screenshot / Live Demo)*
> 
> "Let’s look at the live interface:
> - **Top-Left (Active Working Buffer & Delimiter Status)**: Shows the current code editor with real-time delimiter balancing status. Notice the '+ Write Line' and 'Bad Syntax' test buttons.
> - **Center (Interactive Terminal)**: An interactive pseudo-terminal supporting custom CLI commands (`write`, `stage`, `commit`, `undo`, `redo`, `checkout`, `diff`).
> - **Top-Right (Dual-Stack Visualizer)**: Shows the Undo and Redo LIFO stacks in real-time.
> - **Middle-Right (Staging Area FIFO)**: Displays pending modifications waiting for WAL commit.
> - **Bottom-Left (Live Diff Inspector)**: Computes dynamic diffs against HEAD.
> - **Bottom-Center (Commit History)**: Visualizes the parent-child linked commit chain (HEAD -> ROOT).
> - **Bottom-Right (Hash Table DJB2 Inspector)**: Visualizes the 16 hash buckets, active nodes, collision metrics, and deduplication counter."

---

### Slide 10: Conclusion & Key Learnings
- **Slide Title**: Key Takeaways & Future Horizons
- **Duration**: ~45 seconds

#### What to Say (Script):
> "To conclude:
> 1. **De-mystified Version Control**: We proved that complex systems like Git and WAL databases are practical applications of foundational Data Structures.
> 2. **Mastery of Low-Level Mechanics**: By banning built-in dictionaries and queues, we implemented custom collision handling, pointer chasing, and rolling hash functions.
> 3. **Educational Value**: The project bridges the gap between academic theory and visual system engineering.
> 
> Thank you! I would now be happy to take any questions or demonstrate specific features in the live app."

---

## Anticipated Viva / Examiner Questions & Answers

**Q1: Why did you implement DJB2 and Polynomial Rolling Hash instead of SHA-256?**
> *Answer*: "SHA-256 is a standard cryptographic library primitive in Python's `hashlib`. Utilizing it would bypass the core challenge of implementing hashing algorithms from first principles. By coding DJB2 and Polynomial Rolling Hash ourselves, we demonstrate modulo arithmetic, base-prime multipliers, separate chaining collision resolution, and dynamic load-factor rehashing."

**Q2: What happens if two different contents produce the same hash bucket index?**
> *Answer*: "Our HashTable uses **Separate Chaining**. Each bucket is the head of a singly linked list of `HashNode` objects. If two keys map to the same bucket index, the second node is prepended to the chain. Key equality check (`node.key == key`) disambiguates during retrieval."

**Q3: How does deduplication work in your engine?**
> *Answer*: "Before creating a new storage entry, we compute the content fingerprint. If the fingerprint already exists in our HashTable, we do not allocate a new payload. Instead, the new Commit object's `blob_hash` points to the existing entry, saving memory."
