# Banker Algorithm Deadlock-Avoidance

Deployed Link:https://bankers-algorithm.streamlit.app/

CSC203 - Operating Systems | Spring 2026 | UIT University, Department of Computer Science

---

## Overview

Banker's Treasury is a visual, interactive simulator of **Dijkstra's Banker's Algorithm**, the
classic operating-system technique for **deadlock avoidance**. You define a system of processes
and resource types, run the **safety algorithm** to decide whether the current allocation state is
safe, and watch the resulting **safe execution sequence play out step by step over time**. You can
also submit **live resource requests** and see whether they are Approved, must Wait, or are Rejected.

## Features

- **Safety analysis** - computes the `Need` matrix and decides if the state is safe, returning a concrete safe sequence.
- **Time-stepped simulation** - replays the safe sequence over discrete steps `t0, t1, ... tn`, with a timeline scrubber and an adjustable playback speed, showing the `Work` vector grow.
- **Deadlock diagnosis** - for unsafe states, shows which processes are permanently blocked and exactly which resources they are short of.
- **Live request checker** - classifies a request as Approved / Wait / Rejected and shows the resulting matrices.
- **One-click presets** - Safe (textbook), Deadlock, Wait, Rejected, and Minimal scenarios.
- **Visual dashboard** - safety gauge, reserves vault, and live holdings/utilisation metrics.

## Project Structure

```
src/                       Source code
  backend.py               BankersAlgorithm: is_safe_state(), request_resources()
  middleware.py            BankerFacade: validation + UI-ready operations (Facade pattern)
  frontend.py              Streamlit two-page UI (Setup + Simulation)
  run.py                   Application entry point
  requirements.txt         Python dependencies
  .streamlit/config.toml   Theme configuration
DOCS AND VIDEOS/           Report (.docx/.pdf), Presentation (.pptx), Proposal
README.md                  This file
```

## Requirements

- **Python 3.10+**
- Packages: `streamlit`, `streamlit-facade`, `numpy`, `pandas`

## How to Run

1. (Optional) create and activate a virtual environment.
2. Install the dependencies:

   ```bash
   pip install -r src/requirements.txt
   ```

3. Launch the app from the `src/` folder:

   ```bash
   cd src
   streamlit run run.py
   ```

4. The app opens in your browser at `http://localhost:8501`.

## Usage

1. **Setup page** - choose a scenario preset (or set the number of processes/resources, the
   Available vector, and edit the Max-demand and Allocation matrices), then press
   **Run safety analysis**.
2. **Simulation page** - read the verdict (SAFE / UNSAFE) on the gauge and audit panel.
   - For a **safe** state, use the **Time step** scrubber or the **Seconds per step** speed slider
     and press **Play** to watch the settlement ledger advance over time.
   - For an **unsafe** state, read the **Deadlock Diagnosis** (blocked processes and shortfall table).
3. **Request Terminal** - pick a requesting process, enter a request vector, and press
   **Check request validity** to see Approved / Wait / Rejected.

## Operating-System Concepts Demonstrated

Deadlock and the four Coffman conditions, safe vs unsafe states, deadlock avoidance, and the
Banker's Algorithm (Available / Max / Allocation / Need matrices, the safety algorithm, and the
resource-request algorithm).
