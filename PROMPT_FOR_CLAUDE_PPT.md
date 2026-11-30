# PROMPT FOR CLAUDE (Copy & Paste this into Claude)

```markdown
You are an expert software architect, computer science educator, and presentation designer. 
I have built an advanced Computer Science project called "Vision: In-Memory Version Control & Transaction Engine". 

Please generate a professional, high-scoring, academic/industry-grade PowerPoint Presentation (PPT) outline and slide content (ready to be converted to slides or Marp/reveal.js/vba) based on the detailed specifications and technical details provided below.

---

### PROJECT OVERVIEW:
- **Project Name**: Vision (Version Control & Transaction Engine)
- **Concept**: A lightweight, in-memory Version Control System and Transaction Engine built 100% from scratch to demonstrate low-level Data Structures and Algorithms (DSA) without using any built-in collections (no `dict`, `set`, or `deque`).
- **Core Features**:
  1. **Dual-Stack Transaction Rollback**: Undo/Redo mechanism implemented using pure node-based Stacks (LIFO) tracking transactional state changes.
  2. **Delimiter Balancing Parser**: Stack-based bracket matcher verifying equilibrium of (), [], and {} before staging code.
  3. **Write-Ahead Staging Queue (WAL)**: FIFO Linked Queue with head/tail pointers implementing database WAL semantics, tagging uncommitted modifications with monotonic Log Sequence Numbers (LSN).
  4. **Content-Addressable Storage (CAS) with Deduplication**: A custom Hash Table using DJB2 rolling bitwise hash + Polynomial Rolling Hash for 40-character fingerprints, using Separate Chaining collision handling and dynamic load-factor rehashing (threshold > 0.75). Commits with identical file contents point to existing memory nodes with zero extra allocation.
  5. **Live Time-Travel & Diff Engine**: Historical checkout via commit hash pointers and line-by-line diff calculation against HEAD.
  6. **Dual Interface**: Command-line interactive shell + Desktop GUI designed in a high-contrast Neo-Brutalist design language.
- **Tech Stack**:
  - Backend/Engine: Python 3.10+ (pure OOP, explicit node pointers, zero third-party collections)
  - Bridge & Packaging: PyWebView (zero-overhead native webview window with bidirectional Python <-> JS RPC)
  - Frontend: Vanilla HTML5, CSS3, JavaScript (Neo-Brutalist aesthetic, real-time live visualizers for stacks, queues, hash buckets, and diffs)
  - Testing: Python `unittest` framework (17 automated unit tests covering 100% pass rate)

---

### SLIDE DECK STRUCTURE TO GENERATE:
Please create a comprehensive 10 to 12-slide presentation structure. For EVERY slide, provide:
1. **Slide Title & Subtitle**
2. **Visual Layout & Diagram Suggestion** (e.g. 2-column layout, Mermaid.js diagram, data flow chart, or screenshot callouts)
3. **Slide Content & Bullet Points** (Concise, impactful, high-value bullet points with technical keywords: O(1) complexities, CAS, WAL, LIFO/FIFO, DJB2, Separate Chaining)
4. **Speaker Notes / Narration Script** (Word-for-word talking points explaining the 'why', 'how', and 'benefit')
5. **Why We Used This / Design Decisions** (Highlight why this structure or tech was chosen over alternatives)

#### Specific Slides Required:
- **Slide 1**: Title, Hook & Project Identity (Neo-Brutalist In-Memory VCS)
- **Slide 2**: Problem Statement & Academic Motivation (Why build a VCS from first principles without built-in dicts?)
- **Slide 3**: High-Level System Architecture & Layering (DSA Primitives -> Version Engine -> PyWebView -> Neo-Brutalist Dashboard)
- **Slide 4**: Subsystem 1: Dual-Stack Transaction Engine & Delimiter Validation (LIFO, Undo/Redo state machine, Stack-based bracket balancing)
- **Slide 5**: Subsystem 2: Write-Ahead Staging Queue (FIFO, Log Sequence Numbers, Database WAL semantics)
- **Slide 6**: Subsystem 3: Content-Addressable Storage & Deduplication (Custom Hash Table, DJB2, Polynomial Rolling Hash, Separate Chaining, 0-byte duplicate commit savings)
- **Slide 7**: Algorithmic Complexity Table (Stack, Queue, Hash Table, CAS, Checkout in Big-O notation for Time & Space)
- **Slide 8**: Tech Stack Justification & Trade-Offs (Python vs C++, PyWebView vs Electron/Tkinter, Vanilla JS vs React)
- **Slide 9**: Live UI Tour & Dashboard Walkthrough (Explaining the 6 visual panels: Active Working Buffer, Interactive CLI, Dual-Stack visualizer, Staging FIFO, Diff Inspector, Commit History, Hash Table DJB2 Inspector)
- **Slide 10**: Testing, Robustness & Verification (17/17 Unit Tests, boundary conditions, stack underflow, hash collision stress)
- **Slide 11**: Future Scope & Engineering Roadmap (Persistent disk B-Trees, Multi-branch DAG merging, 3-way merge conflict resolution)
- **Slide 12**: Summary & Viva Q&A Guide (Top 3 anticipated examiner questions with crisp technical answers)

Format the output cleanly in Markdown with tables, code blocks, and clear headings.
```
