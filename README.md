# AI Unit Banter for Battle for Wesnoth

![Wesnoth Version](https://img.shields.io/badge/Wesnoth-1.18%2B-blue)
![Python](https://img.shields.io/badge/Python-3.8%2B-green)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)

- **Deep-RP Gameplay Showcase (v4.3):** [Watch Deep-RP Backstories, Boss Duel & Rank Evolution on YouTube][(https://youtube.com)](https://youtu.be/q41BSxs-JpM?si=mrvI2letffcguEM5)
- **Full Scenario Playthrough (v4.1):** [Watch Full Campaign Scenario Playthrough on YouTube][(https://youtube.com)](https://youtu.be/KPvMiFPTTeA?si=A46VC5gNZ9VZ3P4-)

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud LLM (**LM Studio**, **Ollama**, **Player2**, **KoboldCpp**, **OpenRouter**, **DeepSeek**, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time—or via an instant pre-generated global dialogue pool—to strikes, weapon specials, damage types, terrain advantages, near-death survival, level-ups, and death, complete with unique AI-generated personalities and multi-sentence backstories that evolve as your troops survive and advance in rank.

---

## ✨ Key Features

- **⚡ Zero-Latency Combat (`Smart Pool` & `Real-time`):** Choose between live per-strike generation for maximum improvisation or **Smart Pool**, which pre-generates a global scenario cache (`scenario_matrix.json`) in the background for **0-second combat delay**, auto-refills used lines, and works seamlessly offline.
- **📖 4 Context Depth Levels (`Lite` / `Balanced` / `Full` / `Deep-RP`):** Control token usage and narrative depth from ultra-compact prompts (`Lite`, ~120–150 tokens) and everyday play (`Balanced` / `Full`) up to **Deep-RP**, where every named unit receives a multi-sentence personal backstory and motivation (*"why they are here"*) that shapes their combat lines, survival cries, and rank evolution.
- **💬 5 In-Game Display Styles (`Dialog` / `Floating + Chat` / `Floating Only` / `Chat Only` / `Hybrid`):** Read classic portrait dialogue popups, switch to non-blocking floating text above units' heads + chat log messages (best paired with `Smart Pool` for zero-pause battles), or use `Hybrid` mode so regular soldiers speak over the map while Leaders, Heroes, Deaths, and Level-Ups open portrait popups.
- **🎭 Unchained AI Personalities & Rank Evolution (`AI-Gen` / `Presets`):** By default (`AI-Gen`), the LLM invents a unique, persistent personality for every named soldier, hero, and boss based on their class, race, traits, and level—and evolves their dossier when they advance in rank (`post advance`) while preserving their core quirks. You can also switch back to 12 classic preset archetypes (`Presets`) anytime in Menu `[1]` for smaller or older local models.
- **🔍 In-Game Persona Inspector (Right-Click Menu):** Right-click any named unit on the battlefield and select **View AI Persona** to read their current AI-generated profile or Deep-RP backstory directly inside Wesnoth.
- **🗡️ Deep Tactical & Weapon Special Awareness:** Reads active weapon specials (`backstab`, `poison`, `slow`, `charge`, `drain`, `berserk`, `marksman`, `magical`, `firststrike`), attack range and damage types (`blade`, `pierce`, `impact`, `fire`, `cold`, `arcane`), resistance multipliers, tile defense, time of day, and severe wounds.
- **🩸 Near-Death Survival Cries:** Units that barely survive a clash (dropping below 25% HP or 10 HP) react immediately to cheating death.
- **🐺 Biological Realism:** Enforces strict species boundaries—feral beasts, giant insects/arachnids, and mindless zombies express raw instincts and creature sounds rather than human speeches, while sentient undead (skeletons, ghosts, ghouls, liches) utter grim, chilling threats.
- **👑 Smart 1-on-1 Leader Retorts:** Bosses and faction leaders hear the exact battle cry shouted by their attacker and deliver direct, context-aware retorts when first engaged, challenged by Heroes, or pushed past HP thresholds (65% and 30%).
- **🔌 Zero-Dependency Bridge:** Built purely on Python's standard library (`urllib`)—no `pip install` required on Windows, Linux, or macOS. Supports any local or cloud OpenAI-compatible endpoint, including the **Player2** desktop app.

---

## 🆕 What's New in v4.3.0 — Deep-RP & Non-Blocking Map Dialogue

- **Deep-RP Mode (`Ctx: Deep-RP` in Menu `[4]`):** Added a 4th context tier with customizable backstory length (default 5 sentences, customizable to any length) that generates rich origins and personal motives (*"why they are here"*) for every named soldier, hero, and enemy leader, dynamically evolving as they level up.
- **5 In-Game Display Styles (`Menu [3]`):** Added `Dialog Popup`, `Floating + Chat`, `Floating Only`, `Chat Only`, and `Hybrid` (non-blocking floating text + chat for regular soldiers; portrait popups for Leaders, Heroes, Deaths, and Level-Ups) with full replay synchronization (`wesnoth.synchronize_choice`).
- **Weapon Specials, Range & Damage Type Context:** Units now recognize active weapon specials (`backstab`, `poison`, `slow`, `charge`, `drain`, `berserk`, `marksman`, `magical`, `firststrike`), attack range, and elemental damage (`fire`, `cold`, `arcane`) across strikes, deaths, and promotions.
- **Near-Death Survival Trigger (`NEAR_DEATH`):** Added `attack_end` detection when a fighter survives a clash with critical HP remaining.
- **Anti-Repetition & Mounted Rider Safeguards:** Per-unit recent line memory prevents repeated openings, and mounted cavalry/riders strictly describe the sapient rider rather than the mount.

### Previous Highlights (v4.1 – v4.2)
- **3-Tier Token Saving (`Lite` / `Balanced` / `Full`):** Lightweight prompt modes for cloud/Player2 play alongside 1-on-1 boss duel memory (`clash_context`).
- **Freeform AI Personalities (`AI-Gen`) & Rank Evolution:** Persistent dossiers across campaign scenarios with automatic updates on `post advance` and right-click `View AI Persona` inspection.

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
Open **LM Studio**, **Ollama**, or the **Player2** desktop app (for playing with cloud models without a local GPU) and start the OpenAI-compatible server:
- **LM Studio default:** `http://localhost:1234/v1/chat/completions`
- **Player2 local app (no-GPU / cloud play):** `http://localhost:4315/v1/chat/completions` — select your preferred model directly inside the [Player2](https://player2.game) desktop app (for reasoning models like Gemini Flash, keep `Max tokens` at `1200–1500`; use `Lite` or `Balanced` context level in Menu `[4]` to save energy).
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

---

## ⚙️ Configuration (`bridge_config.json`)

All settings are saved automatically in `AI_Unit_Banter/bridge_config.json`. You can reconfigure them anytime via the startup menu (`[1]`–`[4]` to edit groups, `D` to reset defaults, `C` to wipe unit personas, `S` to wipe the scenario pool):

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `generation_mode` | `"realtime"` | `"realtime"` (live per strike) or `"smart_pool"` (0s pre-generated pool + auto-refill & offline fallback). |
| `context_level` | `"full"` | Prompt detail & token usage: `"lite"`, `"balanced"`, `"full"`, or `"deep_rp"` (multi-sentence backstories & motives). |
| `deep_rp_sentences` | `5` | Target backstory length in sentences when `context_level` is `"deep_rp"` (2+). |
| `display_mode` | `"dialog"` | In-game UI style: `"dialog"`, `"floating_chat"`, `"floating"`, `"chat"`, or `"hybrid"`. |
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
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint (`http://localhost:4315/v1/chat/completions` for Player2). |
| `model` | `""` | Model identifier (leave empty for LM Studio / Player2 auto-select; required for Ollama/cloud APIs). |
| `max_tokens` | `500` | Maximum output tokens ceiling per reply (1200–1500 recommended for cloud reasoning models). |
| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |

---

## 🙏 Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).  
Special thanks to **Aries_the_Fifth** for the scenario pre-generation and offline dialogue pool concept, **LeRobber** for the Deep-RP backstory suggestion, and **mctom** for the weapon specials & floating map text ideas.
