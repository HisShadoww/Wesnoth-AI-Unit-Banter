# AI Unit Banter for Battle for Wesnoth

![Wesnoth Version](https://img.shields.io/badge/Wesnoth-1.18%2B-blue)
![Python](https://img.shields.io/badge/Python-3.8%2B-green)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)

Bring your **Battle for Wesnoth (1.18+)** campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud LLM (LM Studio, Ollama, KoboldCpp, OpenRouter, DeepSeek, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react to strikes, weapon effectiveness, terrain advantages, critical wounds, level-ups, and death—complete with persistent personalities and scenario lore.

---

## ✨ Key Features

- **⚡ Zero-Latency Combat (`Smart Pool` & `Real-time`):** Choose between live per-strike generation for maximum improvisation or **Smart Pool**, which pre-generates a global scenario cache (`scenario_matrix.json`) in the background for **0-second combat delay**, auto-refills used lines, and works seamlessly offline.
- **🎭 Persistent Personas & VIP Lore:** Automatically assigns 12 distinct archetypes to regular soldiers and generates persistent, contrasting character dossiers for Leaders and Heroes across your campaign (`units_personas.json`).
- **🗺️ Deep Tactical Awareness:** Units evaluate both their own tile and their target's tile (e.g., attacking from a castle into hills), weapon resistances, time of day, severe wounds, grammatical gender, and creature types (including custom add-on units).
- **👑 Smart Leader Retorts:** Bosses and faction leaders deliver varied replies when first engaged, challenged by Heroes, or pushed past HP thresholds (65% and 30%) without spamming on every minor hit.
- **💀 Death & Level-Up Speeches:** Units utter dying breaths (`last breath`) when slain and triumphant remarks upon advancing (`post advance`).
- **🔌 Zero-Dependency Bridge:** Built purely on Python's standard library (`urllib`)—no `pip install` required on Windows, Linux, or macOS. Supports any local or cloud OpenAI-compatible endpoint.

---

## 🆕 What's New in v4.0

- **`Smart Pool` Mode & Offline Fallback:** Background scenario pre-generation (`Fast` / `Balanced` / `Full` detail levels) with cross-scenario reuse and offline resilience. *(Special thanks to **Aries_the_Fifth** for the pre-generation pool concept!)*
- **Expanded Archetypes & Pacing:** Added 3 new soldier archetypes (coin-hungry mercenary, zealous crusader, fatalistic stoic — 12 total), improved target gender accuracy, and faster enemy officer death events in `Real-time` mode.
- **4-Group Settings Menu & Debug Logs:** Replaced linear setup prompts with a categorized interactive menu (`[1]`–`[4]`), added verbose console timing logs (`debug_mode`), and introduced `[S]` to wipe the scenario cache.

---

## 🚀 Installation & Quick Start

> **Important:** If you download the standalone `wesnoth_bridge.exe` from Releases, make sure to also grab `_main.cfg` and `_info.cfg` (or download the full repository `.zip`) so *Battle for Wesnoth* recognizes the add-on.

### 1. Install the Wesnoth Add-on
1. Locate your Wesnoth 1.18 `add-ons` directory:
   - **Windows:** `Documents\My Games\Wesnoth1.18\data\add-ons\`
   - **Linux:** `~/.local/share/wesnoth/1.18/data/add-ons/`
   - **macOS:** `~/Library/Application Support/Wesnoth_1.18/data/add-ons/`
2. Create a folder named `AI_Unit_Banter` inside `add-ons` and place `_main.cfg`, `_info.cfg`, and the bridge files inside it.
3. Launch *Battle for Wesnoth* and press **F5** in the Main Menu to reload the add-on cache.

### 2. Start Your LLM Server
Open **LM Studio**, **Ollama**, or another local inference server, load a model, and start the OpenAI-compatible server (default: `http://localhost:1234/v1/chat/completions`). Alternatively, prepare your cloud API URL and key.

### 3. Run the Bridge
- **Windows (Standalone):** Double-click `wesnoth_bridge.exe`.
- **Windows / Linux / macOS (Python 3):**
  ```bash
  python3 wesnoth_bridge.py
  ```
Review the settings in the terminal, adjust any group (`[1]`–`[4]`) if needed, or press **Enter** to start immediately.

### 4. Enable in Game
When starting a Campaign or Local Multiplayer match, open **Modifications** and check **AI Unit Banter**.

---

## ⚙️ Configuration (`bridge_config.json`)

All settings are saved automatically in `AI_Unit_Banter/bridge_config.json`. You can reconfigure them anytime via the startup menu (`[1]`–`[4]` to edit groups, `D` to reset defaults, `C` to wipe unit personas, `S` to wipe the scenario pool):

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `generation_mode` | `"realtime"` | `"realtime"` (live per strike) or `"smart_pool"` (0s pre-generated pool + auto-refill & offline fallback). |
| `pool_detail` | `"fast"` | Pre-gen depth for `smart_pool`: `"fast"` (~150 cells), `"balanced"` (~350 cells), or `"full"` (all map terrains). |
| `language` | `"English"` | Output language for unit dialogue (e.g., `"English"`, `"Russian"`, `"German"`). |
| `regular_chance` | `45` | Percentage chance (`0–100`) for regular soldiers to speak on attack. |
| `regular_death_chance` | `65` | Percentage chance (`0–100`) for regular soldiers to speak on death (Heroes & Leaders always speak). |
| `hero_chance` | `75` | Percentage chance (`0–100`) for loyal/hero officers to speak on attack. |
| `hero_epic_once` | `true` | Limits long 3-sentence officer speeches to once per scenario and against Leaders. |
| `leader_defend_reply` | `true` | Enables boss/leader retorts when attacked. |
| `level_up_reply` | `true` | Enables triumph speeches when a unit levels up. |
| `custom_style_prompt` | `""` | Optional tone/style modifier injected into the system prompt (e.g., *"Grimdark, Shakespearean"*). |
| `debug_mode` | `false` | Enables verbose console logs for background pool generation and API timings. |
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint. |
| `model` | `""` | Model identifier (leave empty for LM Studio auto-select; required for Ollama/cloud APIs). |
| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |

---

## 🙏 Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).  
Special thanks to **Aries_the_Fifth** for the scenario pre-generation and offline dialogue pool concept.
