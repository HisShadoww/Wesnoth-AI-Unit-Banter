# AI Unit Banter for Battle for Wesnoth

![Wesnoth Version](https://img.shields.io/badge/Wesnoth-1.18%2B-blue) ![Python](https://img.shields.io/badge/Python-3.8%2B-green) ![Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)

- **Deep-RP Gameplay Showcase (v4.3):** [Watch Deep-RP Backstories, Boss Duel & Rank Evolution on YouTube](https://youtu.be/q41BSxs-JpM?si=mrvI2letffcguEM5)
- **Full Scenario Playthrough (v4.1):** [Watch Full Campaign Scenario Playthrough on YouTube](https://youtu.be/KPvMiFPTTeA?si=A46VC5gNZ9VZ3P4-)

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud LLM (**LM Studio**, **Ollama**, **Player2**, **KoboldCpp**, **OpenRouter**, **DeepSeek**, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time—or via an instant pre-generated global dialogue pool—to strikes, weapon specials, damage types, terrain advantages, near-death survival, level-ups, death, and end-of-turn commander councils, complete with unique AI-generated personalities and multi-sentence backstories that evolve as your troops survive and advance in rank.

---

## ✨ Key Features

- **⚡ Zero-Latency Combat (`Smart Pool` & `Real-time`):** Choose between live per-strike generation for maximum improvisation or **Smart Pool**, which pre-generates a global scenario cache (`scenario_matrix.json`) in the background for **0-second combat delay**, auto-refills used lines, skips disabled (`0%`) unit categories to save tokens/time, and works seamlessly offline.
- **🎖️ Commander Battle Councils (`Off` / `Dynamic` / `Every Round` / `Every Turn`):** Visible faction leaders comment on the flow of battle at the end of turns or full rounds—reacting to casualties, kills, fresh reinforcements, severely wounded commanders, fallen leaders, and alliance dynamics. In `Real-time`, visible commanders engage in a sequential relay conversation where each speaker hears and answers the previous one.
- **📉 Level-Weighted Battlefield Morale & Personal Warband Status:** Commanders evaluate both headcounts and total troop levels (`0.5` for Lvl 0 units) across their own side, allies, and visible enemies (`LAST_STAND`, `OUTNUMBERED`, `DOMINATING`, `EVEN`), plus an individual `PERSONAL FORCES CRIPPLED` alert when a commander's own warband drops below 15% of alliance strength.
- **📖 4 Context Depth Levels (`Lite` / `Balanced` / `Full` / `Deep-RP`):** Control token usage and narrative depth from ultra-compact prompts (`Lite`, ~250–340 tokens live / ~110 tokens per pool line) and everyday play (`Balanced` / `Full`) up to **Deep-RP**, where every named unit receives a multi-sentence personal backstory and motivation (*"why they are here"*) that shapes their combat lines, survival cries, and rank evolution.
- **💬 5 In-Game Display Styles (`Dialog` / `Floating + Chat` / `Floating Only` / `Chat Only` / `Hybrid`):** Read classic portrait dialogue popups, switch to non-blocking floating text above units' heads + chat log messages (best paired with `Smart Pool` for zero-pause battles), or use `Hybrid` mode so regular soldiers speak over the map while Leaders, Heroes, Deaths, and Level-Ups open portrait popups.
- **🎭 Unchained AI Personalities & Rank Evolution (`AI-Gen` / `Presets`):** By default (`AI-Gen`), the LLM invents a unique, persistent personality for every named soldier, hero, and boss based on their class, race, traits, and level—and evolves their dossier when they advance in rank (`post advance`) while preserving their core quirks. You can also switch back to 12 classic preset archetypes (`Presets`) anytime in Menu `[1]` for smaller or older local models.
- **🔍 In-Game Persona Inspector (Right-Click Menu):** Right-click any named unit on the battlefield and select **View AI Persona** to read their current AI-generated profile or Deep-RP backstory directly inside Wesnoth.
- **🗡️ Deep Tactical & Weapon Special Awareness:** Reads active weapon specials (`backstab`, `poison`, `slow`, `charge`, `drain`, `berserk`, `marksman`, `magical`, `firststrike`, `plague`), attack range and damage types (`blade`, `pierce`, `impact`, `fire`, `cold`, `arcane`), resistance multipliers, tile defense, time of day, and severe wounds.
- **🩸 Near-Death Survival Cries:** Units that barely survive a clash (dropping below 25% HP or 10 HP) react immediately to cheating death.
- **🐺 Biological Realism:** Enforces strict species boundaries—feral beasts, giant insects/arachnids, and mindless zombies express raw instincts and creature sounds rather than human speeches, while sentient undead (skeletons, ghosts, ghouls, liches) utter grim, chilling threats.
- **👑 Smart 1-on-1 Leader Retorts:** Bosses and faction leaders hear the exact battle cry shouted by their attacker and deliver direct, context-aware retorts when first engaged, challenged by Heroes, or pushed past HP thresholds (65% and 30%).
- **🔌 Zero-Dependency Bridge:** Built purely on Python's standard library (`urllib`)—no `pip install` required on Windows, Linux, or macOS. Supports any local or cloud OpenAI-compatible endpoint, including the **Player2** desktop app.

---

## 🆕 What's New in v4.6.0 — Level-Weighted Councils, Plague Reactions & Token-Lite Councils

- **Level-Weighted Alliance Balance & Personal Warband Tracking:**
  - Commander Councils now calculate both unit headcount and total combat levels (`0.5` for Lvl 0 units) separately for a commander's own side, allied sides, and visible enemies—preventing swarms of Lvl 0 zombies or bats from skewing morale assessments.
  - Added individual `[PERSONAL FORCES CRIPPLED]` detection (`<15%` of total alliance strength from Round 2+), allowing a battered ally to acknowledge heavy personal losses even when their broader coalition holds the advantage.
- **Plague Curse Combat & Death Reactions:**
  - Attackers wielding `plague` weapons against living foes now receive necromantic tactical cues, victims slain by plague outside villages react to feeling the curse twist their bodies (`PLAGUE_RAISE`), and Plague Zombie rises are logged in the killer's round summary.
- **Kill Attribution, Allied Hero Losses & Veteran Casualty Names:**
  - Commander round summaries now record who struck the killing blow (`by Killer [Class]`), alert allied commanders when a friendly `HERO` falls, and include personal names for fallen Lvl 3+ veterans (`Name [Lvl 3 Class]`).
- **Token-Optimized Lite & Balanced Commander Councils:**
  - Added dedicated lightweight council prompt builders for `Lite` (~530–670 prompt tokens for a 4-leader council) and `Balanced` (~900–930 prompt tokens) alongside updated, transparent token-usage labels in Settings `[4]`.

### Previous Highlights (v4.1 – v4.5)
- **v4.5.0 — Smarter Councils, AMLA & Boss Monster Realism:** Added fallen-leader memory across rounds, strict alliance & kill-ownership checks (`[ALLY OF]` / `[ENEMY OF]`), illumination/alignment awareness (including static underground caves), `new turn` round council flow without fog/shroud friction, strict third-person biological realism for `HERO`/`LEADER` monsters, and in-place AMLA personality hardening.
- **v4.4.0 — Commander Councils & Morale Shifts:** Added 4 end-of-turn/round commander commentary modes (`Off`, `Dynamic`, `Every Round`, `Every Turn`), real-time battlefield morale states (`LAST_STAND`, `OUTNUMBERED`, `DOMINATING`), `0%` chance cell skipping in `Smart Pool`, and full AI-vs-AI Observer mode support.
- **v4.3.0 — Deep-RP & Non-Blocking Map Dialogue:** Added `Deep-RP` multi-sentence backstories, 5 display modes (`Dialog`, `Floating + Chat`, `Floating Only`, `Chat Only`, `Hybrid`), weapon specials awareness, and `NEAR_DEATH` survival cries.
- **v4.1 – v4.2 — Smart Pool & AI-Gen Personalities:** Added zero-latency background scenario pre-generation (`scenario_matrix.json`), freeform AI-generated personalities with rank evolution, right-click `View AI Persona` inspection, and 3-tier token saving (`Lite` / `Balanced` / `Full`).

---

## 🚀 Installation & Quick Start

> **Important:** If you download the standalone `wesnoth_bridge.exe` from Releases, make sure to also grab `_main.cfg` and `_info.cfg` (or download the full repository `.zip`) so *Battle for Wesnoth* recognizes the add-on.

### 1. Install the Wesnoth Add-on
1. Locate your Wesnoth 1.18 `add-ons` directory:
   - **Windows:** `Documents/My Games/Wesnoth1.18/data/add-ons/`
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
| `commander_turn_mode` | `"dynamic"` | Commander end-of-turn/round commentary: `"off"`, `"dynamic"`, `"every_round"`, or `"every_turn"`. |
| `pool_detail` | `"fast"` | Pre-gen depth for `smart_pool`: `"fast"` (Leaders + universal cells), `"balanced"` (+ Heroes & top 4 terrains), or `"full"` (all map terrains). |
| `use_archetypes` | `false` | `false` (`AI-Gen`): unique AI-generated personality per unit + rank evolution. `true` (`Presets`): 12 classic archetypes for smaller models. |
| `language` | `"English"` | Output language for unit dialogue (e.g., `"English"`, `"Russian"`, `"German"`). |
| `regular_chance` | `45` | Percentage chance (0–100) for regular soldiers to speak on attack (`0` skips regular attack cells in `smart_pool`). |
| `regular_death_chance` | `65` | Percentage chance (0–100) for regular soldiers to speak on death (`0` skips death cells in `smart_pool`; Heroes & Leaders always speak). |
| `hero_chance` | `75` | Percentage chance (0–100) for loyal/hero officers to speak on attack (`0` skips hero cells in `smart_pool`). |
| `hero_epic_once` | `true` | Limits long 3-sentence officer speeches to once per scenario and against Leaders. |
| `leader_defend_reply` | `true` | Enables boss/leader retorts when attacked. |
| `level_up_reply` | `true` | Enables triumph speeches when a unit levels up (`false` skips level-up cells in `smart_pool`). |
| `custom_style_prompt` | `""` | Optional tone/style modifier injected into the system prompt (e.g., `"Grimdark, Shakespearean"`). |
| `debug_mode` | `false` | Enables verbose console logs for background pool generation and API timings. |
| `llm_url` | `"http://localhost:1234/v1/chat/completions"` | Local or cloud OpenAI-compatible chat completions endpoint (`http://localhost:4315/v1/chat/completions` for Player2). |
| `model` | `""` | Model identifier (leave empty for LM Studio / Player2 auto-select; required for Ollama/cloud APIs). |
| `max_tokens` | `1500` | Maximum output tokens ceiling per reply (100–4000; `1500` prevents truncation on reasoning models and multi-commander councils). |
| `api_key` | `""` | Optional Bearer API key for cloud OpenAI-compatible services. |

---

## 🙏 Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).  
Special thanks to **Aries_the_Fifth** for the scenario pre-generation and offline dialogue pool concept, **LeRobber** for the Deep-RP backstory suggestion, and **mctom** for the weapon specials & floating map text ideas.
