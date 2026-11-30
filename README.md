# AI Unit Banter for Battle for Wesnoth



Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud Large Language Model (LM Studio, Ollama, KoboldCpp, OpenRouter, DeepSeek, or any OpenAI-compatible API).



Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time—or via an instant pre-generated global dialogue pool—to attacks, weapon effectiveness, terrain advantages, critical wounds, level-ups, and death, complete with persistent personalities and scenario lore.



## Features



- **Zero-Dependency Python Bridge:** Uses only Python's standard library (`urllib`), requiring no `pip install` steps on Windows, Linux, or macOS.

- **Two Generation Modes (`Real-time` & `Smart Pool`):** Choose between live per-strike LLM generation for maximum improvisation or **Smart Pool** for **0-second combat latency**, background scenario pre-generation (`Fast` / `Balanced` / `Full`), auto-refilling, and seamless offline fallback.

- **Local & Cloud LLM Support:** Works out of the box with local servers (LM Studio, Ollama) and supports optional `model` and `api_key` settings for cloud OpenAI-compatible APIs.

- **Persistent Unit Personas & VIP Lore:** Automatically assigns 12 distinct archetypes to regular soldiers and generates persistent, contrasting character dossiers for Leaders and Heroes across your campaign (`units_personas.json`). Includes `[C]` (personas) and `[S]` (scenario cache) database wipe options in the startup menu.

- **Tactical & Dual-Terrain Context:** Units react separately to their own tile and their opponent's tile (e.g., attacking from a castle into hills or villages), weapon resistances/vulnerabilities, time of day, severe wounds, grammatical gender, and creature nature (including custom add-on units).

- **Smart Leader Defense Retorts:** Enemy bosses and faction leaders deliver varied retorts when first engaged, challenged by Heroes/Leaders, or pushed past HP thresholds (65% and 30%) without spamming every minor hit.

- **Death & Level-Up Speeches:** Units utter dying breaths (`last breath`) when slain and triumphant speeches upon advancing (`post advance`).

- **Customizable Frequency & Tone:** Compact 4-group interactive setup saved to `bridge_config.json` lets you configure generation mode, talk chances, output language (English, Russian, German, etc.), custom style prompts, and verbose `Debug` logs.



## What's New in v4.0



- **New `Smart Pool` Mode & Offline Fallback:** Pre-generates scenario dialogue in the background (`Fast` / `Balanced` / `Full` detail levels) for **0-second combat latency**, builds a global reusable pool across campaigns and multiplayer maps (`scenario_matrix.json`), automatically refills used lines in the background, and continues working seamlessly if the LLM server is turned off. *(Special thanks to **Aries_the_Fifth** for suggesting the scenario pre-generation pool concept!)*

- **Expanded Archetypes & Real-time Refinements:** Added 3 new soldier archetypes (coin-hungry mercenary, zealous crusader, fatalistic stoic — 12 total), improved target gender accuracy, and sped up enemy officer death events in `Real-time` mode.

- **Redesigned 4-Group Settings Menu + Debug Mode:** Replaced linear prompts with a clean categorized menu (`[1]`–`[4]`), added verbose console timing/progress logs (`debug_mode`), and added a `[S]` hotkey to wipe `scenario_matrix.json`.



## Installation



> **Important Note on Downloads:** If you download only the standalone `wesnoth_bridge.exe` from the Releases section, remember to also download the add-on folder files (`_main.cfg` and `_info.cfg`) from the repository (or the full `.zip` archive) so *Battle for Wesnoth* can load the modification!



### 1. Install the Wesnoth Add-on

1. Locate your Wesnoth 1.18 `add-ons` folder:

   - **Windows:** `DocumentsMy GamesWesnoth1.18dataadd-ons`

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

Review the settings overview in the terminal, edit any group (`[1]`–`[4]`) if desired, or press **Enter** to start immediately.



### 4. Enable in Game

When starting a Campaign or Local Multiplayer match in *Battle for Wesnoth*, open the **Modifications** list and check **AI Unit Banter**.



## Configuration (`bridge_config.json`)



Settings are saved automatically inside `AI_Unit_Banter/bridge_config.json` and can be reconfigured anytime via the 4-group startup menu (or press `D` to reset defaults, `C` to wipe `units_personas.json`, and `S` to wipe `scenario_matrix.json`):



| Parameter | Default | Description |

| :--- | :--- | :--- |

| `generation_mode` | `"realtime"` | Dialogue mode: `"realtime"` (live per strike) or `"smart_pool"` (0s pre-generated pool + auto-refill & offline fallback). |

| `pool_detail` | `"fast"` | Pre-gen depth for `smart_pool`: `"fast"` (~150 cells), `"balanced"` (~350 cells), or `"full"` (all map terrains). |

| `language` | `"English"` | Free-text language name for unit dialogue (e.g., `"English"`, `"Russian"`). |

| `regular_chance` | `45` | Percentage chance (0–100) for regular units to speak on attack. |

| `regular_death_chance` | `65` | Percentage chance (0–100) for regular units to speak on death (Heroes & Leaders always speak). |

| `hero_chance` | `75` | Percentage chance (0–100) for loyal/hero officers to speak on attack. |

| `hero_epic_once` | `true` | Limits long 3-sentence officer speeches to once per scenario + vs. Leaders. |

| `leader_defend_reply` | `true` | Enables boss/leader retorts when attacked. |

| `level_up_reply` | `true` | Enables triumph speeches when a unit levels up. |

| `custom_style_prompt` | `""` | Optional tone modifier injected into the system prompt. |

| `debug_mode` | `false` | Enables verbose console logs for background pool generation and timings. |

| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint. |

| `model` | `""` | Optional model identifier (leave empty for LM Studio auto-select; required for cloud APIs). |

| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |



## Credits



Created by **HisShadow** with AI assistance (**Google Gemini**).  

Special thanks to **Aries_the_Fifth** for the scenario pre-generation and offline dialogue pool idea.


