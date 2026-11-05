# ResearchIQ — Cross-Encoder Local Performance & Memory Benchmark
**Stage:** Phase 4 (Track A: Stage 4.1 Cross-Encoder Reranking Pipeline)  
**Execution Timestamp:** 2026-11-05 01:47:50 UTC  
**Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2`  
**Hardware Platform:** Windows 11 (AMD64)  
**Logical Processors:** 12  
**Python Runtime:** 3.12.10  

---

## 1. Executive Summary

Empirical benchmarking was executed locally to establish exact CPU inference latency and memory footprints on this specific host machine without relying on external estimates.

- **Model Load Time:** **99.94 s** (initial download + initialization from disk cache into RAM).
- **First Inference (Cold-Start, 1 pair):** **107.30 ms** (kernel trace & tensor allocation).
- **Traced Python Memory Footprint:**
  - Initial Traced Memory: **0.00 MB**
  - Post-Load Traced Memory: **305.08 MB** (Model Python Heap Delta: **+305.08 MB**)
  - Peak Traced Memory during 20-pair inference: **307.38 MB** (Total Traced Delta: **+307.38 MB**)

---

## 2. Warm Inference Latency across Candidate Batch Sizes

Each batch size was warmed up over 10 iterations, followed by 20 timed measurement runs.

| Candidate Batch Size ($N$) | Mean Latency (ms) | Median Latency (ms) | P95 Latency (ms) | Min Latency (ms) | Max Latency (ms) | Per-Pair Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **5 Pairs** (minimal batch latency test) | **192.66** | 189.56 | 248.19 | 180.77 | 248.19 | 38.53 |
| **10 Pairs** | **323.19** | 313.09 | 436.82 | 305.66 | 436.82 | 32.32 |
| **15 Pairs** | **495.57** | 493.03 | 571.67 | 470.90 | 571.67 | 33.04 |
| **20 Pairs** (Actual Chat Workload: $k=5 \implies \text{fetch\_k}=20$) | **653.66** | 644.41 | 748.68 | 624.54 | 748.68 | 32.68 |

---

## 3. Engineering Latency & Workload Distinction

1. **Clear Distinction Between 5-Pair Benchmark and Chat Workload:**
   - **5-Pair Benchmark (192.66 ms):** Serves as an isolated baseline measurement of minimal batch inference latency. It does **not** represent the standard Chat workload.
   - **Actual Chat Workload (20 Pairs, ~653.66 ms):** In ResearchIQ, when a user asks a question in Chat ($k = 5$), the candidate pool formula $\text{fetch\_k} = \min(\max(5 \times 3, 20), 50)$ retrieves **20 candidates** from ChromaDB. The CrossEncoder evaluates all 20 candidates, resulting in an actual measured latency of **~653.66 ms** (median: 644.41 ms, P95: 748.68 ms).
   - For Deep Research ($k = 8$), the candidate pool is 24 candidates, with projected latency of ~785 ms.

2. **Linear Scalability:**
   - Average per-pair cross-attention latency remains stable at approximately **~32.68 ms per pair**.
   - Sizing the maximum candidate ceiling at $\text{fetch\_k} = 50$ caps peak latency under ~1634 ms in the worst case.

3. **Memory Measurement Scope & Limitations:**
   - Memory figures in this benchmark were measured using Python's standard library `tracemalloc`.
   - `tracemalloc` measures **Python runtime heap allocations** managed by Python's memory allocator (`PyMem_Malloc`).
   - It does **not** capture lower-level native C/C++ memory allocated by `libtorch` or BLAS acceleration libraries outside the Python heap, nor shared system libraries or memory-mapped files.
   - Therefore, the reported +307.38 MB represents Python heap allocations, **not** total operating system Process Resident Set Size (RSS).
