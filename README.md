# AI Unit Banter for Battle for Wesnoth

![Wesnoth Version](https://img.shields.io/badge/Wesnoth-1.18%2B-blue)
![Python](https://img.shields.io/badge/Python-3.8%2B-green)
![Dependencies](https://img.shields.io/badge/Dependencies-None-brightgreen)

**Gameplay Video (v4.1):** [Watch Full Campaign Scenario Playthrough on YouTube](https://youtu.be)

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud LLM (**LM Studio**, **Ollama**, **Player2**, **KoboldCpp**, **OpenRouter**, **DeepSeek**, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time—or via an instant pre-generated global dialogue pool—to strikes, weapon effectiveness, terrain advantages, critical wounds, level-ups, and death, complete with unique AI-generated personalities that evolve as your troops survive and advance in rank.

## ✨ Key Features

- **⚡ Zero-Latency Combat (`Smart Pool` & `Real-time`):** Choose between live per-strike generation for maximum improvisation or **Smart Pool**, which pre-generates a global scenario cache (`scenario_matrix.json`) in the background for **0-second combat delay**, auto-refills used lines, and works seamlessly offline.
- **🎭 Unchained AI Personalities & Rank Evolution (`AI-Gen` / `Presets`):** By default (`AI-Gen`), the LLM invents a unique, persistent 1-sentence personality for every named soldier, hero, and boss based on their class, race, and level—and evolves their profile when they advance in rank (`post advance`) while preserving their core quirks. You can also switch back to 12 classic preset archetypes (`Presets`) anytime in Group `[1]` for smaller or older local models.
- **🔍 In-Game Persona Inspector (Right-Click Menu):** Right-click any named unit on the battlefield and select **View AI Persona** to read their current AI-generated dossier directly inside Wesnoth.
- **🐺 Biological Realism:** Enforces strict species boundaries—feral beasts, giant insects/arachnids, and mindless zombies express raw instincts and creature sounds rather than human speeches, while sentient undead (skeletons, ghosts, ghouls, liches) utter grim, chilling threats.
- **🗺️ Deep Tactical Awareness:** Units evaluate both their own tile and their target's tile (e.g., attacking from a castle into hills or swamps), weapon resistances/vulnerabilities, time of day, severe wounds, grammatical gender, and creature types (including custom add-on units).
- **👑 Smart Leader Retorts:** Bosses and faction leaders deliver varied replies when first engaged, challenged by Heroes, or pushed past HP thresholds (65% and 30%) without spamming on every minor hit.
- **💀 Death & Level-Up Speeches:** Units utter dying breaths (`last breath`) when slain and triumphant remarks upon advancing (`post advance`).
- **🔌 Zero-Dependency Bridge:** Built purely on Python's standard library (`urllib`)—no `pip install` required on Windows, Linux, or macOS. Supports any local or cloud OpenAI-compatible endpoint, including the **Player2** desktop app.

## 🆕 What's New in v4.1 — Unchained Minds

- **Freeform AI-Generated Unit Personalities (`AI-Gen` Default):** Removed rigid preset constraints for capable models—every named soldier, hero, and enemy leader now receives a unique, non-repetitive personality tailored to their class, race, and experience level, with automatic roster cleanup when regular soldiers fall in battle. (Classic 12 preset archetypes remain selectable in Menu `[1]` via `Presets` mode for smaller local models.)
- **Campaign Veteran Persistence & Per-Unit Memory (v4.1.2):** Surviving regular soldiers (`REGULAR`) now retain their AI-generated personalities across campaign scenarios instead of regenerating on every map, and each unit tracks their own recent combat lines to prevent repetitive phrasing.
- **Player2 & Cloud Reasoning Model Support (v4.1.3):** Verified compatibility with the **Player2** desktop app (`http://127.0.0.1:4315/v1/chat/completions`) for playing with cloud models without a local GPU, along with higher token ceilings (`450–500`) so reasoning models never cut off mid-sentence or return empty profiles.
- **Character Evolution on Level-Up:** Surviving veterans who advance to higher tiers (`post advance`) dynamically evolve their persistent biography to reflect their new rank and class while keeping their signature humor, flaws, or speech habits.
- **Right-Click `View AI Persona` Menu Item:** Inspect any named ally, hero, or enemy boss mid-battle via the right-click context menu.
- **Biological Realism & Natural Boss Duels:** Feral creatures and mindless zombies stick strictly to primal instincts and creature vocalizations across all events (including level-ups), while sentient undead keep their eerie threats; boss duels in `AI-Gen` mode react organically from the leader's own personality.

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
Open **LM Studio**, **Ollama**, or the **Player2** desktop app (for playing with cloud models without a local GPU) and start the OpenAI-compatible server:
- **LM Studio default:** `http://localhost:1234/v1/chat/completions`
- **Player2 local app:** `http://127.0.0.1:4315/v1/chat/completions` (select your preferred model directly inside the Player2 app)
- Alternatively, prepare your cloud OpenAI-compatible API URL, model name, and API key.

### 3. Run the Bridge
- **Windows (Standalone):** Double-click `wesnoth_bridge.exe`.
- **Windows / Linux / macOS (Python 3):**
  ```bash
  python3 wesnoth_bridge.py
  ```
Review the settings in the terminal, adjust any group (`[1]`–`[4]`) if needed, or press **Enter** to start immediately.

### 4. Enable in Game
When starting a Campaign or Local Multiplayer match, open **Modifications** and check **AI Unit Banter**.

## ⚙️ Configuration (`bridge_config.json`)

All settings are saved automatically in `AI_Unit_Banter/bridge_config.json`. You can reconfigure them anytime via the startup menu (`[1]`–`[4]` to edit groups, `D` to reset defaults, `C` to wipe unit personas, `S` to wipe the scenario pool):

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `generation_mode` | `"realtime"` | `"realtime"` (live per strike) or `"smart_pool"` (0s pre-generated pool + auto-refill & offline fallback). |
| `pool_detail` | `"fast"` | Pre-gen depth for `smart_pool`: `"fast"` (Leaders + universal cells), `"balanced"` (+ Heroes & top 4 terrains), or `"full"` (all map terrains). |
| `use_archetypes` | `false` | `false` (`AI-Gen`): unique AI-generated personality per unit + rank evolution. `true` (`Presets`): 12 classic archetypes for smaller models. |
| `language` | `"English"` | Output language for unit dialogue (e.g., `"English"`, `"Russian"`, `"German"`). |
| `regular_chance` | `45` | Percentage chance (0–100) for regular soldiers to speak on attack. |
| `regular_death_chance` | `65` | Percentage chance (0–100) for regular soldiers to speak on death (Heroes & Leaders always speak). |
| `hero_chance` | `75` | Percentage chance (0–100) for loyal/hero officers to speak on attack. |
| `hero_epic_once` | `true` | Limits long 3-sentence officer speeches to once per scenario and against Leaders. |
| `leader_defend_reply` | `true` | Enables boss/leader retorts when attacked. |
| `level_up_reply` | `true` | Enables triumph speeches when a unit levels up. |
| `custom_style_prompt` | `""` | Optional tone/style modifier injected into the system prompt (e.g., `"Grimdark, Shakespearean"`). |
| `debug_mode` | `false` | Enables verbose console logs for background pool generation and API timings. |
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint. |
| `model` | `""` | Model identifier (leave empty for LM Studio auto-select; required for Ollama/cloud APIs). |
| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |

## 🙏 Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).  
Special thanks to **Aries_the_Fifth** for the scenario pre-generation and offline dialogue pool concept.
