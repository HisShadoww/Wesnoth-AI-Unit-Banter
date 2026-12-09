# AI Unit Banter for Battle for Wesnoth

!\[Wesnoth Version](https://img.shields.io/badge/Wesnoth-1.18%2B-blue)
!\[Python](https://img.shields.io/badge/Python-3.8%2B-green)
!\[Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)

* **Deep-RP Gameplay Showcase (v4.3):** [Watch Deep-RP Backstories, Boss Duel \& Rank Evolution on YouTube](https://youtu.be/q41BSxs-JpM?si=mrvI2letffcguEM5)
* **Full Scenario Playthrough (v4.1):** [Watch Full Campaign Scenario Playthrough on YouTube](https://youtu.be/KPvMiFPTTeA?si=A46VC5gNZ9VZ3P4-)

Bring your *Battle for Wesnoth* (1.18+) campaigns and skirmishes to life with dynamic, context-aware unit dialogue powered by a local or cloud LLM (**LM Studio**, **Ollama**, **Player2**, **KoboldCpp**, **OpenRouter**, **DeepSeek**, or any OpenAI-compatible API).

Instead of silent battles, your soldiers, officers, leaders, and enemies react in real time—or via an instant pre-generated global dialogue pool—to strikes, weapon specials, damage types, terrain advantages, near-death survival, level-ups, death, and end-of-turn commander councils, complete with unique AI-generated personalities and multi-sentence backstories that evolve as your troops survive and advance in rank.

\---

## ✨ Key Features

* **⚡ Zero-Latency Combat (`Smart Pool` \& `Real-time`):** Choose between live per-strike generation for maximum improvisation or **Smart Pool**, which pre-generates a global scenario cache (`scenario\_matrix.json`) in the background for **0-second combat delay**, auto-refills used lines, skips disabled (`0%`) unit categories to save tokens/time, and works seamlessly offline.
* **🎖️ Commander Battle Councils (`Off` / `Dynamic` / `Every Round` / `Every Turn`):** Visible faction leaders comment on the flow of battle at the end of turns or full rounds—reacting to casualties, kills, fresh reinforcements, severely wounded commanders, fallen leaders, and alliance dynamics. In `Real-time`, visible commanders engage in a sequential relay conversation where each speaker hears and answers the previous one.
* **📉 Battlefield Morale \& Balance Awareness:** Commanders track real-time alliance unit counts and leader health (`LAST\_STAND`, `OUTNUMBERED`, `DOMINATING`, `EVEN`)—shifting from confident bravado to grim desperation or panic when cornered and outnumbered.
* **📖 4 Context Depth Levels (`Lite` / `Balanced` / `Full` / `Deep-RP`):** Control token usage and narrative depth from ultra-compact prompts (`Lite`, \~120–150 tokens) and everyday play (`Balanced` / `Full`) up to **Deep-RP**, where every named unit receives a multi-sentence personal backstory and motivation (*"why they are here"*) that shapes their combat lines, survival cries, and rank evolution.
* **💬 5 In-Game Display Styles (`Dialog` / `Floating + Chat` / `Floating Only` / `Chat Only` / `Hybrid`):** Read classic portrait dialogue popups, switch to non-blocking floating text above units' heads + chat log messages (best paired with `Smart Pool` for zero-pause battles), or use `Hybrid` mode so regular soldiers speak over the map while Leaders, Heroes, Deaths, and Level-Ups open portrait popups.
* **🎭 Unchained AI Personalities \& Rank Evolution (`AI-Gen` / `Presets`):** By default (`AI-Gen`), the LLM invents a unique, persistent personality for every named soldier, hero, and boss based on their class, race, traits, and level—and evolves their dossier when they advance in rank (`post advance`) while preserving their core quirks. You can also switch back to 12 classic preset archetypes (`Presets`) anytime in Menu `\[1]` for smaller or older local models.
* **🔍 In-Game Persona Inspector (Right-Click Menu):** Right-click any named unit on the battlefield and select **View AI Persona** to read their current AI-generated profile or Deep-RP backstory directly inside Wesnoth.
* **🗡️ Deep Tactical \& Weapon Special Awareness:** Reads active weapon specials (`backstab`, `poison`, `slow`, `charge`, `drain`, `berserk`, `marksman`, `magical`, `firststrike`), attack range and damage types (`blade`, `pierce`, `impact`, `fire`, `cold`, `arcane`), resistance multipliers, tile defense, time of day, and severe wounds.
* **🩸 Near-Death Survival Cries:** Units that barely survive a clash (dropping below 25% HP or 10 HP) react immediately to cheating death.
* **🐺 Biological Realism:** Enforces strict species boundaries—feral beasts, giant insects/arachnids, and mindless zombies express raw instincts and creature sounds rather than human speeches, while sentient undead (skeletons, ghosts, ghouls, liches) utter grim, chilling threats.
* **👑 Smart 1-on-1 Leader Retorts:** Bosses and faction leaders hear the exact battle cry shouted by their attacker and deliver direct, context-aware retorts when first engaged, challenged by Heroes, or pushed past HP thresholds (65% and 30%).
* **🔌 Zero-Dependency Bridge:** Built purely on Python's standard library (`urllib`)—no `pip install` required on Windows, Linux, or macOS. Supports any local or cloud OpenAI-compatible endpoint, including the **Player2** desktop app.

\---

## 🆕 What's New in v4.5.0 — Smarter Commander Councils, AMLA \& Boss Monster Realism

* **Polished Commander Councils \& Fallen-Leader Memory:**

  * Commanders now remember fallen Leaders and Heroes across rounds and prioritize major clashes, kills, and promotions over routine low-level recruits instead of bragging about recruits every turn.
  * Added strict alliance \& kill-ownership checks (`\[ALLY OF]` / `\[ENEMY OF]`), preventing allied commanders from threatening each other or stealing credit for another side's kills.
  * Added illumination and alignment awareness (`lawful` / `chaotic` / `liminal` + static underground/indoor lighting detection), so commanders in caves never mention sunrise or nightfall.
* **Seamless Fog of War \& Shroud Round Flow:** Moved `Every Round` council triggers to `new turn` (`turn >= 2`), eliminating double-click "End Turn" friction when enemy leaders are hidden under fog or shroud.
* **Strict Biological Realism for VIP Monsters:** Feral beasts, giant spiders, sea serpents, and tentacles with `HERO` or `LEADER` rank (such as scenario pets and monster bosses) now strictly output third-person creature actions and sounds instead of human speeches, while sapient mounted riders (Wolf Riders, Gryphon Riders) continue speaking normally.
* **AMLA Veteran Hardening \& Fatal Weapon Context:** Max-level veterans advancing via AMLA now evolve their personality in place without hallucinating non-existent rank promotions, and `DEATH` / `NEAR\_DEATH` events now pass the exact fatal weapon and damage type.
* **Included Hotfix Improvements:** Raised default `max\_tokens` ceiling from `500` to `1500` (preventing truncation on reasoning models), eliminated prompt-instruction leakage on `DEATH`, and improved JSON parser fallbacks for localized/nested council replies.

### Previous Highlights (v4.1 – v4.4)

* **v4.4.0 — Commander Councils \& Morale Shifts:** Added 4 end-of-turn/round commander commentary modes (`Off`, `Dynamic`, `Every Round`, `Every Turn`), real-time battlefield morale states (`LAST\_STAND`, `OUTNUMBERED`, `DOMINATING`), `0%` chance cell skipping in `Smart Pool`, and full AI-vs-AI Observer mode support.
* **v4.3.0 — Deep-RP \& Non-Blocking Map Dialogue:** Added `Deep-RP` multi-sentence backstories, 5 display modes (`Dialog`, `Floating + Chat`, `Floating Only`, `Chat Only`, `Hybrid`), weapon specials awareness, and `NEAR\_DEATH` survival cries.
* **v4.1 – v4.2 — Smart Pool \& AI-Gen Personalities:** Added zero-latency background scenario pre-generation (`scenario\_matrix.json`), freeform AI-generated personalities with rank evolution, right-click `View AI Persona` inspection, and 3-tier token saving (`Lite` / `Balanced` / `Full`).

\---

## 🚀 Installation \& Quick Start

> \*\*Important:\*\* If you download the standalone `wesnoth\_bridge.exe` from Releases, make sure to also grab `\_main.cfg` and `\_info.cfg` (or download the full repository `.zip`) so \*Battle for Wesnoth\* recognizes the add-on.

### 1\. Install the Wesnoth Add-on

1. Locate your Wesnoth 1.18 `add-ons` directory:

   * **Windows:** `Documents\\My Games\\Wesnoth1.18\\data\\add-ons\\`
   * **Linux:** `\~/.local/share/wesnoth/1.18/data/add-ons/`
   * **macOS:** `\~/Library/Application Support/Wesnoth\_1.18/data/add-ons/`
2. Create a folder named `AI\_Unit\_Banter` inside `add-ons` and place `\_main.cfg`, `\_info.cfg`, and the bridge files inside it.
3. Launch *Battle for Wesnoth* and press **F5** in the Main Menu to reload the add-on cache.

### 2\. Start Your LLM Server

Open **LM Studio**, **Ollama**, or the **Player2** desktop app (for playing with cloud models without a local GPU) and start the OpenAI-compatible server:

* **LM Studio default:** `http://localhost:1234/v1/chat/completions`
* **Player2 local app (no-GPU / cloud play):** `http://localhost:4315/v1/chat/completions` — select your preferred model directly inside the [Player2](https://player2.game) desktop app (for reasoning models like Gemini Flash, keep `Max tokens` at `1200–1500`; use `Lite` or `Balanced` context level in Menu `\[4]` to save energy).
* Alternatively, prepare your cloud OpenAI-compatible API URL, model name, and API key.

### 3\. Run the Bridge

* **Windows (Standalone):** Double-click `wesnoth\_bridge.exe`.
* **Windows / Linux / macOS (Python 3):**

```bash
  python3 wesnoth\_bridge.py
  ```

Review the settings in the terminal, adjust any group (`\[1]`–`\[4]`) if needed, or press **Enter** to start immediately.

### 4\. Enable in Game

When starting a Campaign or Local Multiplayer match, open **Modifications** and check **AI Unit Banter**.

\---

## ⚙️ Configuration (`bridge\_config.json`)

All settings are saved automatically in `AI\_Unit\_Banter/bridge\_config.json`. You can reconfigure them anytime via the startup menu (`\[1]`–`\[4]` to edit groups, `D` to reset defaults, `C` to wipe unit personas, `S` to wipe the scenario pool):

|Parameter|Default|Description|
|-|-|-|
|`generation\_mode`|`"realtime"`|`"realtime"` (live per strike) or `"smart\_pool"` (0s pre-generated pool + auto-refill \& offline fallback).|
|`context\_level`|`"full"`|Prompt detail \& token usage: `"lite"`, `"balanced"`, `"full"`, or `"deep\_rp"` (multi-sentence backstories \& motives).|
|`deep\_rp\_sentences`|`5`|Target backstory length in sentences when `context\_level` is `"deep\_rp"` (2+).|
|`display\_mode`|`"dialog"`|In-game UI style: `"dialog"`, `"floating\_chat"`, `"floating"`, `"chat"`, or `"hybrid"`.|
|`commander\_turn\_mode`|`"dynamic"`|Commander end-of-turn/round commentary: `"off"`, `"dynamic"`, `"every\_round"`, or `"every\_turn"`.|
|`pool\_detail`|`"fast"`|Pre-gen depth for `smart\_pool`: `"fast"` (Leaders + universal cells), `"balanced"` (+ Heroes \& top 4 terrains), or `"full"` (all map terrains).|
|`use\_archetypes`|`false`|`false` (`AI-Gen`): unique AI-generated personality per unit + rank evolution. `true` (`Presets`): 12 classic archetypes for smaller models.|
|`language`|`"English"`|Output language for unit dialogue (e.g., `"English"`, `"Russian"`, `"German"`).|
|`regular\_chance`|`45`|Percentage chance (0–100) for regular soldiers to speak on attack (`0` skips regular attack cells in `smart\_pool`).|
|`regular\_death\_chance`|`65`|Percentage chance (0–100) for regular soldiers to speak on death (`0` skips death cells in `smart\_pool`; Heroes \& Leaders always speak).|
|`hero\_chance`|`75`|Percentage chance (0–100) for loyal/hero officers to speak on attack (`0` skips hero cells in `smart\_pool`).|
|`hero\_epic\_once`|`true`|Limits long 3-sentence officer speeches to once per scenario and against Leaders.|
|`leader\_defend\_reply`|`true`|Enables boss/leader retorts when attacked.|
|`level\_up\_reply`|`true`|Enables triumph speeches when a unit levels up (`false` skips level-up cells in `smart\_pool`).|
|`custom\_style\_prompt`|`""`|Optional tone/style modifier injected into the system prompt (e.g., `"Grimdark, Shakespearean"`).|
|`debug\_mode`|`false`|Enables verbose console logs for background pool generation and API timings.|
|`llm\_url`|`"http://localhost:1234/v1/chat/completions"`|Local or cloud OpenAI-compatible chat completions endpoint (`http://localhost:4315/v1/chat/completions` for Player2).|
|`model`|`""`|Model identifier (leave empty for LM Studio / Player2 auto-select; required for Ollama/cloud APIs).|
|`max\_tokens`|`1500`|Maximum output tokens ceiling per reply (100–4000; `1500` prevents truncation on reasoning models and multi-commander councils).|
|`api\_key`|`""`|Optional Bearer API key for cloud OpenAI-compatible services.|

\---

## 🙏 Credits

Created by **HisShadow** with AI assistance (**Google Gemini**).  
Special thanks to **Aries\_the\_Fifth** for the scenario pre-generation and offline dialogue pool concept, **LeRobber** for the Deep-RP backstory suggestion, and **mctom** for the weapon specials \& floating map text ideas.

