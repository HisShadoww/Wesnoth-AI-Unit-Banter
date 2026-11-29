# AI Unit Banter for Battle for Wesnoth

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud Large Language Model (LM Studio, Ollama, KoboldCpp, OpenRouter, DeepSeek, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time to attacks, weapon effectiveness, terrain advantages, critical wounds, level-ups, and death—complete with persistent personalities and scenario lore.

## Features

- **Zero-Dependency Python Bridge:** Uses only Python's standard library (`urllib`), requiring no `pip install` steps on Windows, Linux, or macOS.
- **Local & Cloud LLM Support:** Works out of the box with local servers (LM Studio, Ollama) and supports optional `model` and `api_key` settings for cloud OpenAI-compatible APIs.
- **Persistent Unit Personas & VIP Lore:** Automatically assigns distinct archetypes to regular soldiers and generates persistent, contrasting character dossiers for Leaders and Heroes across your campaign (`units_personas.json`). Includes a `[C]` database wipe option in the startup menu.
- **Tactical & Dual-Terrain Context:** Units react separately to their own tile and their opponent's tile (e.g., attacking from a castle into hills or villages), weapon resistances/vulnerabilities, time of day, severe wounds, grammatical gender, and creature nature (including custom add-on units).
- **Smart Leader Defense Retorts:** Enemy bosses and faction leaders deliver varied retorts when first engaged, challenged by Heroes/Leaders, or pushed past HP thresholds (65% and 30%) without spamming every minor hit.
- **Death & Level-Up Speeches:** Units utter dying breaths (`last breath`) when slain and triumphant speeches upon advancing (`post advance`).
- **Customizable Frequency & Tone:** Interactive setup saved to `bridge_config.json` lets you configure talk chances, output language (English, Russian, German, etc.), and custom style prompts (e.g., *grimdark*, *black humor*, *epic archaic*).

## What's New in v3.9

- **Dual-Terrain & Tactical Awareness:** Split terrain tracking (`SP_TERRAIN` vs. `TG_TERRAIN`) with human-readable tile names, plus dynamic combat reactions to weapon resistances, vulnerabilities, and terrain defense.
- **Persistent Campaign VIPs & Contrasting Personalities:** Heroes and Leaders now retain their generated personas across scenarios in a campaign and receive distinct, non-repetitive personality angles.
- **Smart Boss Retort Pacing:** Leaders respond on first hit, when challenged by Heroes/Leaders, and at 65% / 30% HP thresholds, eliminating repetitive dialogue spam.
- **Gender & Creature Voice Adaptation:** Added unit gender tracking and generalized vocal rules so civilized units speak cleanly while beasts, monsters, and savage tribes use fitting vocalizations.
- **Cloud API Options & Persona Wipe (`[C]`):** Added optional `model` and `api_key` fields to `bridge_config.json`, `Enter`-to-keep editing, and a `[C]` hotkey to clear `units_personas.json`.

## Installation

> **Important Note on Downloads:** If you download only the standalone `wesnoth_bridge.exe` from the Releases section, remember to also download the add-on folder files (`_main.cfg` and `_info.cfg`) from the repository (or the full `.zip` archive) so *Battle for Wesnoth* can load the modification!

### 1. Install the Wesnoth Add-on
1. Locate your Wesnoth 1.18 `add-ons` folder:
   - **Windows:** `Documents\My Games\Wesnoth1.18\data\add-ons\`
   - **Linux:** `~/.local/share/wesnoth/1.18/data/add-ons/`
   - **macOS:** `~/Library/Application Support/Wesnoth_1.18/data/add-ons/`
2. Create a folder named `AI_Unit_Banter` inside `add-ons` and place `_main.cfg` and `_info.cfg` inside it.
3. Launch *Battle for Wesnoth* and press **F5** in the Main Menu to reload the add-on cache.

### 2. Start Your LLM Server
Open **LM Studio**, **Ollama**, or your preferred local inference server, load a model, and start the OpenAI-compatible local server (default: `http://localhost:1234/v1/chat/completions`). Alternatively, configure a cloud OpenAI-compatible endpoint and API key during bridge setup.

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

Settings are saved automatically inside `AI_Unit_Banter/bridge_config.json` and can be reconfigured anytime by pressing `N` at startup (or press `C` to wipe `units_personas.json`):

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
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint. |
| `model` | `""` | Optional model identifier (leave empty for LM Studio auto-select; required for cloud APIs). |
| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |

## Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).
