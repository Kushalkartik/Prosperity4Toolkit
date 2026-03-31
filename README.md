# 📈 Prosperity Universal Quant Terminal

An advanced, high-frequency algorithmic trading visualizer and local backtesting suite built specifically for the **IMC Prosperity 4** challenge.

Unlike standard backtesters that only output a final P&L graph, this terminal acts as a **Microstructure X-Ray Machine**. It allows quants to visualize fractional slippage, shadow order books, and background market-maker interactions tick-by-tick.

---

## 📑 Table of Contents
1. [Core Features](#-core-features)
2. [Repository Architecture](#-repository-architecture)
3. [Installation & Setup](#-installation--setup)
4. [Operating the Terminal](#-operating-the-terminal)
5. [The Shadow Book Protocol (Bot Formatting)](#-the-shadow-book-protocol-bot-formatting)
6. [Assumptions & Strict Formatting Rules](#-assumptions--strict-formatting-rules)

---

## ✨ Core Features

### 🔍 1. Interactive L3 Order Book DOM
A frame-by-frame Depth of Market (DOM) visualizer that accurately maps the market spread and liquidity depth for any specific millisecond. Use the built-in **◀ Prev Tick** and **Next Tick ▶** stepper to walk through massive volatility spikes frame-by-frame.

### 👻 2. Shadow Book Telemetry
This terminal bridges the gap between what your bot *wanted* to do and what *actually* happened. By embedding a specific telemetry print statement in your bot, the terminal extracts your unexecuted limit orders and overlays them onto the DOM as **hologram (hatched) bars**. Instantly see if your pricing logic is correct but your queue position is too deep.

### ⚡ 3. Granular Execution Tracking
The DOM separates executions into three distinct visual categories so you can analyze liquidity flow:
* **🟢 Neon Green Tags:** Your bot successfully bought liquidity.
* **🔴 Neon Red Tags:** Your bot successfully sold liquidity.
* **⚙️ Gray Market Tags:** Background trades between anonymous market participants (e.g., Rhianna trading with Valentina). Use this to map competitor flow and front-run sloppy trades.

### 🧮 4. Custom Indicator Sandbox
Test new mathematical theories on the fly. The terminal includes a UI code box where you can write raw Python logic (e.g., `result = df['close'].rolling(20).mean()`) and instantly compile it as a TradingView-style overlay or bottom pane without restarting the server.

### 🚀 5. Universal Log Parser
A highly aggressive regex parsing engine that accepts both local C++ engine logs and official AWS Sandbox `.log`, `.json`, or `.zip` files. It strips out master JSON wrappers, escaped quotes, and anomalies to guarantee a clean data feed.

---

## 🏗️ Repository Architecture

To ensure the local engine and parser run smoothly, your local directory must strictly follow this structure:

```text
prosperity-quant-terminal/
│
├── app.py                      # Main Streamlit Dashboard Application
├── indicators.py               # Library of quant indicators (Z-Score, KAMA, Volatility, etc.)
├── custom_bt.py                # Wrapper script for the local C++ backtest engine
├── template_bot.py             # Boilerplate bot containing the required Shadow Book telemetry
│
├── requirements.txt            # Python dependencies
├── README.md                   # This documentation file
├── .gitignore                  # Prevents data bloat in GitHub
│
├── bot/                        # 📁 Directory for your team's strategy files
│   └── bot_6.py                # Example: Your active trading algorithm
│
├── data/                       # 📁 Directory for official IMC CSV price data
│   └── (e.g., prices_round_1_day_0.csv)
│
└── logs/                       # 📁 Directory where custom_bt.py saves execution results
    └── local_engine.log
```
<<<<<<< HEAD
🛠️ Installation & Setup
Prerequisites
Python 3.9, 3.10, or 3.11 installed.

Git installed.

Step 1: Clone the Repository
Bash
git clone https://github.com/YOUR_USERNAME/prosperity-quant-terminal.git
cd prosperity-quant-terminal
Step 2: Install Dependencies
Install the required packages using pip:

Bash
pip install -r requirements.txt
Step 3: Launch the Terminal
Bash
streamlit run app.py
A browser window will automatically open to http://localhost:8501.

🕹️ Operating the Terminal
The terminal supports two completely distinct modes of operation depending on what stage of testing you are in.

Mode 1: Visualizing Official Platform Logs (Sandbox/Submissions)
Run your algorithm on the official IMC Prosperity website.

Download the resulting log file (usually a .log or .zip file).

In the terminal, use the Left Sidebar (Data Upload) to drag and drop the file.

Navigate to the ⚙️ Visual Backtest tab.

Click "🚀 Render Uploaded Platform Log".

Mode 2: Running a Local Engine Simulation
Ensure your bot script (e.g., bot_6.py) is placed inside the /bot folder.

Ensure the IMC data CSVs are placed inside the /data folder.

Navigate to the ⚙️ Visual Backtest tab.

Select "Run Local Backtest (Custom Engine)".

Use the dropdowns to select your Bot and the Target Data (Specific Day or All Days).

Click "🚀 Execute Local Trade Simulation". The terminal will compile the bot, run the simulation, parse the new log, and instantly render the results.

📡 The Shadow Book Protocol (Bot Formatting)
CRITICAL: For the visualizer to render your unfilled orders (Hologram Bars), your bot must transmit telemetry to the standard output in a highly specific JSON string format.

The Required Boilerplate
At the very end of your bot's run() method, immediately before the return result, conversions, traderData statement, you must iterate through your generated orders and print them using the SHADOW_BOOK: prefix.

Use this exact snippet:

Python
import json # Must be imported at the top of your bot file
=======
```

---

## 🛠️ Installation & Setup

### Prerequisites
- Python **3.9, 3.10, or 3.11** installed.
- Git installed.

### Step 1: Clone the Repository
```bash
git clone https://github.com/YOUR_USERNAME/prosperity-quant-terminal.git
cd prosperity-quant-terminal
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Launch the Terminal
```bash
streamlit run app.py
```

A browser window will automatically open to `http://localhost:8501`.

---

## 🕹️ Operating the Terminal

The terminal supports two completely distinct modes of operation depending on what stage of testing you are in.

### Mode 1: Visualizing Official Platform Logs (Sandbox/Submissions)
1. Run your algorithm on the official IMC Prosperity website.
2. Download the resulting log file (usually a `.log` or `.zip` file).
3. In the terminal, use the **Left Sidebar (Data Upload)** to drag and drop the file.
4. Navigate to the **⚙️ Visual Backtest** tab.
5. Click **"🚀 Render Uploaded Platform Log"**.

### Mode 2: Running a Local Engine Simulation
1. Ensure your bot script (e.g., `bot_6.py`) is placed inside the `/bot` folder.
2. Ensure the IMC data CSVs are placed inside the `/data` folder.
3. Navigate to the **⚙️ Visual Backtest** tab.
4. Select **"Run Local Backtest (Custom Engine)"**.
5. Use the dropdowns to select your **Bot** and the **Target Data** (Specific Day or All Days).
6. Click **"🚀 Execute Local Trade Simulation"**. The terminal will compile the bot, run the simulation, parse the new log, and instantly render the results.

---

## 📡 The Shadow Book Protocol (Bot Formatting)

> **CRITICAL:** For the visualizer to render your unfilled orders (Hologram Bars), your bot must transmit telemetry to the standard output in a highly specific JSON string format.

### The Required Boilerplate

At the very end of your bot's `run()` method, immediately before the `return result, conversions, traderData` statement, you must iterate through your generated orders and print them using the `SHADOW_BOOK:` prefix.

Use this **exact** snippet:

```python
import json  # Must be imported at the top of your bot file
>>>>>>> 05162f7 (Add README.md)

# ... inside your run() method, after generating the 'result' dictionary ...

# ==========================================
# --- SHADOW BOOK TELEMETRY INJECTION ---
# ==========================================
shadow_book = []
for symbol, orders in result.items():
    for order in orders:
        shadow_book.append({
            "symbol": symbol,
            "price": order.price,
            "quantity": order.quantity,
            "type": "BUY" if order.quantity > 0 else "SELL"
        })

# The parser specifically hunts for this exact string signature:
if shadow_book:
    print(f"SHADOW_BOOK:{state.timestamp}:{json.dumps(shadow_book)}")
# ==========================================

return result, conversions, traderData
<<<<<<< HEAD
⚠️ Assumptions & Strict Formatting Rules
To ensure the terminal does not crash and the data lines up perfectly, adhere to the following rules:

Time Input Format: When manually jumping to a specific time in the DOM visualizer, you must use standard HH:MM:SS (e.g., 00:01:45) or MM:SS format.

Tick Interval Assumption: The DOM engine assumes standard Prosperity tick formatting where 1 Tick = 100 milliseconds. Inputting 00:00:29 calculates to exactly Tick ID: 2900.

Product Key Matching: The bot must output standard Product names (e.g., "TOMATOES", "EMERALDS"). If your bot outputs "tomatoes" (lowercase), the DOM filter will not map the shadow orders to the primary exchange data.

Log Tampering: Do not manually edit the .log files generated by the engine. The regex parser inside app.py relies on the exact Trade History: and ActivitiesLog: boundary markers to split the file properly.

Session State: If the app ever hangs or desyncs due to an uploaded corrupted file, simply refresh the browser page. Streamlit will flush the memory nuke cache and rebuild the session state from scratch.
=======
```

---

## ⚠️ Assumptions & Strict Formatting Rules

To ensure the terminal does not crash and the data lines up perfectly, adhere to the following rules:

| Rule | Details |
|---|---|
| **Time Input Format** | When manually jumping to a specific time in the DOM visualizer, use `HH:MM:SS` (e.g., `00:01:45`) or `MM:SS` format. |
| **Tick Interval Assumption** | The DOM engine assumes standard Prosperity tick formatting where **1 Tick = 100 milliseconds**. Inputting `00:00:29` calculates to exactly **Tick ID: 2900**. |
| **Product Key Matching** | The bot must output standard Product names (e.g., `"TOMATOES"`, `"EMERALDS"`). Lowercase names (e.g., `"tomatoes"`) will **not** be mapped by the DOM filter. |
| **Log Tampering** | Do **not** manually edit `.log` files generated by the engine. The regex parser relies on exact `Trade History:` and `ActivitiesLog:` boundary markers. |
| **Session State** | If the app hangs due to a corrupted file upload, refresh the browser. Streamlit will flush the cache and rebuild session state from scratch. |
>>>>>>> 05162f7 (Add README.md)
