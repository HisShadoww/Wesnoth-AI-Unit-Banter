# AI Unit Banter for Battle for Wesnoth

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local Large Language Model (LM Studio, Ollama, KoboldCpp, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time to attacks, critical wounds, level-ups, and death—complete with persistent personalities and scenario lore.

## Features

- **Zero-Dependency Python Bridge:** Uses only Python's standard library (`urllib`), requiring no `pip install` steps on Windows, Linux, or macOS.
- **Persistent Unit Personas:** Automatically assigns distinct archetypes to regular soldiers (grumpy veterans, boastful brawlers, nervous rookies) and generates lore-accurate dossiers for Leaders and Heroes (`units_personas.json`).
- **Tactical & Combat Awareness:** Units dynamically react to weapon types, damage resistances/vulnerabilities, terrain defense advantages, time of day, severe wounds, gender, and creature nature (including custom add-on units).
- **Smart Leader Defense Retorts:** Enemy bosses and faction leaders deliver varied retorts when first engaged, challenged by Heroes/Leaders, or pushed past HP thresholds (65% and 30%) without spamming every minor hit (`DEFEND_LEADER`).
- **Death & Level-Up Speeches:** Units utter dying breaths (`last breath`) when slain and triumphant speeches upon advancing (`post advance`).
- **Customizable Frequency & Tone:** Interactive setup saved to `bridge_config.json` lets you configure talk chances for regular units vs. officers, output language (English, Russian, German, etc.), and custom style prompts (e.g., *grimdark*, *black humor*, *epic archaic*).

## What's New in v3.8

- **Tactical Resistance & Terrain Reactions:** Attackers now notice when weapons bounce off armored/skeletal foes, crush vulnerable targets, or struggle on unfavorable terrain.
- **Smart Boss Retort Pacing:** Leaders respond on first hit, when challenged by Heroes/Leaders, and at 65% / 30% HP thresholds, eliminating repetitive dialogue spam.
- **Grammatical Gender & Dynamic Creature Voices:** Added unit gender tracking and dynamic voice adaptation for undead, beasts, and custom mod races.

## Installation

### 1. Install the Wesnoth Add-on
1. Locate your Wesnoth 1.18 `add-ons` folder:
   - **Windows:** `Documents\My Games\Wesnoth1.18\data\add-ons\`
   - **Linux:** `~/.local/share/wesnoth/1.18/data/add-ons/`
   - **macOS:** `~/Library/Application Support/Wesnoth_1.18/data/add-ons/`
2. Create a folder named `AI_Unit_Banter` inside `add-ons` and place `_main.cfg` and `_info.cfg` inside it.
3. Launch *Battle for Wesnoth* and press **F5** in the Main Menu to reload the add-on cache.

### 2. Start Your Local LLM Server
Open **LM Studio**, **Ollama**, or your preferred local inference server, load a model, and start the OpenAI-compatible local server (default: `http://localhost:1234/v1/chat/completions`).

### 3. Run the Bridge
- **Windows (Standalone Executable):** Double-click `wesnoth_bridge.exe`.
- **Windows / Linux / macOS (Python 3):** Run:
  ```bash
  python3 wesnoth_bridge.py
  ```
Follow the quick terminal prompts (or press **Enter** to use the recommended defaults).

### 4. Enable in Game
When starting a Campaign or Local Multiplayer match in *Battle for Wesnoth*, open the **Modifications** list and check **AI Unit Banter**.

## Configuration (`bridge_config.json`)

Settings are saved automatically inside `AI_Unit_Banter/bridge_config.json` and can be reconfigured anytime by pressing `N` at startup:

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `language` | `"English"` | Free-text language name for unit dialogue (e.g., `"English"`, `"Russian"`). |
| `regular_chance` | `45` | Percentage chance (0–100) for regular units to speak on attack. |
| `regular_death_chance` | `65` | Percentage chance (0–100) for regular units to speak on death (Heroes & Leaders always speak). |
| `hero_chance` | `75` | Percentage chance (0–100) for loyal/hero officers to speak on attack. |
| `hero_epic_once` | `true` | Limits long 3-sentence officer speeches to once per scenario + vs. Leaders. |
| `leader_defend_reply` | `true` | Enables boss/leader retorts when attacked. |
| `level_up_reply` | `true` | Enables triumph speeches when a unit levels up. |
| `custom_style_prompt` | `""` | Optional tone modifier injected into the system prompt. |
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local OpenAI-compatible chat completions endpoint. |

## Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).
