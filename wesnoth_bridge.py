import time
import os
import re
import json
import random
import platform
import urllib.request
import urllib.error
from collections import deque


def detect_wesnoth_userdata() -> str:
    system = platform.system()
    home = os.path.expanduser("~")
    candidates = []

    if system == "Windows":
        docs = os.path.join(home, "Documents")
        candidates.extend([
            os.path.join(docs, "My Games", "Wesnoth1.18"),
            os.path.join(docs, "My Games", "Wesnoth1.16"),
            os.path.join(home, "OneDrive", "Documents", "My Games", "Wesnoth1.18"),
        ])
    elif system == "Darwin":
        app_sup = os.path.join(home, "Library", "Application Support")
        candidates.extend([
            os.path.join(app_sup, "Wesnoth_1.18"),
            os.path.join(app_sup, "Wesnoth_1.16"),
        ])
    else:
        candidates.extend([
            os.path.join(home, ".local", "share", "wesnoth", "1.18"),
            os.path.join(home, ".local", "share", "wesnoth", "1.16"),
            os.path.join(home, ".var", "app", "org.wesnoth.Wesnoth", "data", "wesnoth", "1.18"),
            os.path.join(home, "snap", "wesnoth", "current", ".local", "share", "wesnoth", "1.18"),
        ])

    for path in candidates:
        if os.path.isdir(path):
            return path
    return candidates[0] if candidates else os.getcwd()


USER_DIR = detect_wesnoth_userdata()
PERSIST_FILE = os.path.join(USER_DIR, "persist", "ai_bridge.cfg")
ADDON_DIR = os.path.join(USER_DIR, "data", "add-ons", "AI_Unit_Banter")
REPLY_FILE = os.path.join(ADDON_DIR, "ai_reply.cfg")
TMP_FILE = os.path.join(ADDON_DIR, "ai_reply.tmp")
PERSONAS_FILE = os.path.join(ADDON_DIR, "units_personas.json")
CONFIG_FILE = os.path.join(ADDON_DIR, "bridge_config.json")

DEFAULT_CONFIG = {
    "llm_url": "http://localhost:1234/v1/chat/completions",
    "model": "",
    "api_key": "",
    "language": "English",
    "regular_chance": 45,
    "hero_chance": 75,
    "regular_death_chance": 65,
    "hero_epic_once": True,
    "leader_defend_reply": True,
    "level_up_reply": True,
    "custom_style_prompt": ""
}

recent_lines = deque(maxlen=10)
hero_spoken_epic = set()
leader_state = {}
stats = {"spoken": 0, "skipped": 0}

ARCHETYPES = [
    "boastful brawler who loves showing off in front of the ranks and exaggerating exploits",
    "grumpy veteran constantly complaining about the weather, mud, commanders, and lack of rest",
    "grim cynic with dark humor who greets every danger with a wry smirk",
    "hot-headed, reckless daredevil charging straight into the thick of battle",
    "cold-blooded professional who speaks curtly, practically, and strictly to the point",
    "nervous rookie talking loudly to hype themselves up and hide shaking knees",
    "proud warrior fiercely devoted to their clan, kin, and martial duty",
    "sarcastic mocker who loves ridiculing enemies' appearance and clumsiness",
    "superstitious soldier seeing bad omens and curses in every shadow"
]

VIP_TRAIT_SEEDS = [
    "a stern, pragmatic tactician who wastes no words and judges every move by cold efficiency",
    "a sardonic, sharp-tongued veteran who masks battle fatigue behind dry, biting humor",
    "a fierce, fiery zealot who speaks with passionate conviction and unyielding wrath",
    "a calm, stoic protector who prioritizes the lives of their comrades over personal glory",
    "an arrogant, theatrical aristocrat who treats war like a grand stage for their own legend",
    "a grim, fatalistic realist who expects the worst yet refuses to yield an inch of ground"
]

DEFEND_LEADER_ANGLES = [
    "React with cold, aristocratic disdain—treat the attacker like a pesky insect beneath your notice.",
    "React with fierce battlefield fury—roar a threat about making an example of them in front of their army.",
    "React with tactical confidence—bark a sharp remark mocking their technique, positioning, or weapon choice.",
    "React with grim resolve—warn them that striking a commander carries a heavy blood price."
]

BOSS_STRIKE_ANGLES = [
    "Deliver a bold, dramatic challenge (2-3 sentences) to the enemy commander, staying strictly true to your own personality!",
    "Deliver an intense, memorable battle speech (2-3 sentences) about taking down the enemy leader, fitting your character's voice!",
    "Deliver a vivid 2-3 sentence taunt or battle cry aimed directly at the enemy boss, matching your archetype!"
]


def load_json(path: str, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save_json(path: str, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving {path}:", e)


def mask_key(key: str) -> str:
    if not key:
        return "(none / local)"
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


def ask_int(prompt: str, default_val: int) -> int:
    while True:
        raw = input(f"{prompt} [Enter = {default_val}]: ").strip()
        if raw == "":
            return default_val
        if raw.isdigit() and 0 <= int(raw) <= 100:
            return int(raw)
        print("Please enter a whole number between 0 and 100.")


def ask_bool(prompt: str, current_val: bool) -> bool:
    cur_hint = "Y" if current_val else "N"
    raw = input(f"{prompt} [Y/N, Enter = {cur_hint}]: ").strip().lower()
    if raw == "":
        return current_val
    return raw in ("y", "yes", "1", "true")


def ask_str(prompt: str, current_val: str, display_override: str = None) -> str:
    shown = display_override if display_override is not None else (current_val if current_val else "(empty)")
    raw = input(f"{prompt} [Enter = {shown}, '-' to clear]: ").strip()
    if raw == "":
        return current_val
    if raw == "-":
        return ""
    return raw


def clear_personas_interactive():
    print()
    print("!!! WARNING !!!")
    print(f"This will permanently delete: {PERSONAS_FILE}")
    print("All saved soldier archetypes and persistent Hero/Leader dossiers will be wiped")
    print("across ALL campaigns, scenarios, and saved games!")
    confirm = input("Type DELETE in all caps to confirm (or press Enter to cancel): ").strip()
    if confirm == "DELETE":
        if os.path.exists(PERSONAS_FILE):
            try:
                os.remove(PERSONAS_FILE)
                print("-> All unit personas have been permanently deleted.")
            except Exception as e:
                print(f"-> Error deleting personas file: {e}")
        else:
            print("-> Personas file does not exist yet (nothing to delete).")
    else:
        print("-> Deletion cancelled. Unit personas were kept.")


def setup_config() -> dict:
    while True:
        saved = load_json(CONFIG_FILE, None)
        current_personas = load_json(PERSONAS_FILE, {})
        personas_count = len(current_personas) if isinstance(current_personas, dict) else 0

        if saved and isinstance(saved, dict):
            cfg = {**DEFAULT_CONFIG, **saved}
            epic_txt = "Once per scenario + vs Leaders" if cfg["hero_epic_once"] else "Every attack"
            def_txt = "Yes" if cfg["leader_defend_reply"] else "No"
            lvl_txt = "Yes" if cfg["level_up_reply"] else "No"
            style_txt = cfg["custom_style_prompt"] if cfg["custom_style_prompt"] else "(default)"
            model_txt = cfg["model"] if cfg["model"] else "(auto / server default)"
            key_txt = mask_key(cfg["api_key"])

            print()
            print("Saved configuration found:")
            print(f"  - Dialogue language: {cfg['language']}")
            print(f"  - Regular units talk chance: {cfg['regular_chance']}%")
            print(f"  - Officers / Heroes (HERO) talk chance: {cfg['hero_chance']}%")
            print(f"  - Regular units death speech chance: {cfg['regular_death_chance']}%")
            print(f"  - Long dramatic speeches for HERO: {epic_txt}")
            print(f"  - Leader retort when attacked: {def_txt}")
            print(f"  - Triumph speech on Level Up: {lvl_txt}")
            print(f"  - Custom style / tone: {style_txt}")
            print(f"  - LLM API URL: {cfg['llm_url']}")
            print(f"  - Model name: {model_txt}")
            print(f"  - API Key: {key_txt}")
            print(f"  - Saved unit personas in database: {personas_count}")

            choice = input(
                "\n[Enter] - load saved | [D] - reset defaults | [N] - edit manually | [C] - clear unit personas: "
            ).strip().lower()

            if choice == "":
                return cfg
            if choice == "c":
                clear_personas_interactive()
                continue
            if choice == "d":
                save_json(CONFIG_FILE, DEFAULT_CONFIG)
                return DEFAULT_CONFIG.copy()
            if choice == "n":
                base_cfg = cfg
                break
        else:
            print()
            print(f"First run! (Saved unit personas in database: {personas_count})")
            choice = input(
                "[Enter] - defaults (recommended) | [N] - configure manually | [C] - clear unit personas: "
            ).strip().lower()

            if choice == "c":
                clear_personas_interactive()
                continue
            if choice != "n":
                save_json(CONFIG_FILE, DEFAULT_CONFIG)
                return DEFAULT_CONFIG.copy()
            base_cfg = DEFAULT_CONFIG.copy()
            break

    print()
    print("--- Manual Configuration (Press Enter to keep current value) ---")
    language = ask_str("Dialogue language (free text, e.g. English, Russian, German)", base_cfg["language"])
    reg_ch = ask_int("Talk chance for regular soldiers (0-100%)", base_cfg["regular_chance"])
    hero_ch = ask_int("Talk chance for officers / HERO units (0-100%)", base_cfg["hero_chance"])
    death_ch = ask_int("Death speech chance for regular soldiers (0-100%)", base_cfg["regular_death_chance"])
    epic_once = ask_bool("Limit long HERO speeches to 1st attack per scenario + vs Leaders?", base_cfg["hero_epic_once"])
    leader_def = ask_bool("Should Leaders retort when attacked in defense?", base_cfg["leader_defend_reply"])
    level_up = ask_bool("Generate triumph speech when a unit levels up?", base_cfg["level_up_reply"])
    style_raw = ask_str("Custom style / tone (e.g. 'grimdark', 'dry humor')", base_cfg["custom_style_prompt"])
    llm_url = ask_str("LLM API URL (local or cloud OpenAI-compatible)", base_cfg["llm_url"])
    model_name = ask_str("Model name (optional for LM Studio, required for cloud APIs)", base_cfg["model"])
    api_key = ask_str(
        "API Key (leave empty for local LM Studio / Ollama)",
        base_cfg["api_key"],
        display_override=mask_key(base_cfg["api_key"])
    )

    new_cfg = {
        "llm_url": llm_url,
        "model": model_name,
        "api_key": api_key,
        "language": language,
        "regular_chance": reg_ch,
        "hero_chance": hero_ch,
        "regular_death_chance": death_ch,
        "hero_epic_once": epic_once,
        "leader_defend_reply": leader_def,
        "level_up_reply": level_up,
        "custom_style_prompt": style_raw
    }
    save_json(CONFIG_FILE, new_cfg)
    return new_cfg


print("=== AI Unit Banter Bridge v3.9 for Battle for Wesnoth ===")
print(f"Detected Wesnoth userdata path: {USER_DIR}")

if not os.path.isdir(ADDON_DIR):
    print(f"WARNING: Add-on folder not found at {ADDON_DIR}")
    custom_dir = input("Enter full path to Wesnoth userdata folder (or press Enter to continue anyway): ").strip()
    if custom_dir and os.path.isdir(custom_dir):
        USER_DIR = custom_dir
        PERSIST_FILE = os.path.join(USER_DIR, "persist", "ai_bridge.cfg")
        ADDON_DIR = os.path.join(USER_DIR, "data", "add-ons", "AI_Unit_Banter")
        REPLY_FILE = os.path.join(ADDON_DIR, "ai_reply.cfg")
        TMP_FILE = os.path.join(ADDON_DIR, "ai_reply.tmp")
        PERSONAS_FILE = os.path.join(ADDON_DIR, "units_personas.json")
        CONFIG_FILE = os.path.join(ADDON_DIR, "bridge_config.json")

config = setup_config()
personas = load_json(PERSONAS_FILE, {})

for old_file in (PERSIST_FILE, REPLY_FILE):
    if os.path.exists(old_file):
        try:
            with open(old_file, "w", encoding="utf-8") as f:
                f.write("")
        except Exception:
            pass


def call_llm_raw(system_prompt: str, user_prompt: str, max_tokens: int = 180, temp: float = 0.85) -> str:
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": temp,
        "max_tokens": max_tokens
    }

    if config.get("model"):
        payload["model"] = config["model"]

    url_lower = config["llm_url"].lower()
    if "localhost" in url_lower or "127.0.0.1" in url_lower:
        payload["reasoning_effort"] = "none"

    headers = {"Content-Type": "application/json"}
    if config.get("api_key"):
        headers["Authorization"] = f"Bearer {config['api_key']}"

    req_data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        config["llm_url"],
        data=req_data,
        headers=headers,
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw_body = resp.read().decode("utf-8")
            data = json.loads(raw_body)
            choices = data.get("choices") or []
            first_choice = next(iter(choices), {})
            msg = first_choice.get("message", {})
            text = (msg.get("content") or "").strip()
            text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
            return text.replace('"', "'").replace("\n", " ").strip()
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:200]
        except Exception:
            pass
        print(f"LLM HTTP error {e.code}: {e.reason} {err_body}")
        return ""
    except urllib.error.URLError as e:
        print(f"LLM API connection error: {e}")
        return ""
    except Exception as e:
        print(f"LLM request error: {e}")
        return ""


def generate_vip_persona(name: str, unit_type: str, race: str, gender: str, rank: str, scen_id: str, scen_name: str) -> str:
    style_hint = ""
    if config.get("custom_style_prompt"):
        style_hint = f" Style / tone requirement: {config['custom_style_prompt']}."

    existing_vips = [
        v.get("persona", "")
        for k, v in personas.items()
        if isinstance(v, dict) and v.get("rank") in ("LEADER", "HERO") and v.get("persona")
    ]
    avoid_hint = ""
    if existing_vips:
        sample_existing = " | ".join(existing_vips[-5:])
        avoid_hint = (
            f" Make this character distinctly different in personality and speech style from existing heroes "
            f"({sample_existing}). Do NOT repeat identical motivations or phrasing!"
        )

    trait_seed = random.choice(VIP_TRAIT_SEEDS)

    sys_p = (
        "Do not output chain-of-thought or reasoning. Write a very short roleplay character profile "
        "(strictly 1 sentence, under 22 words) for a Battle for Wesnoth character based on scenario lore: "
        f"their distinct personality and speaking style.{style_hint}{avoid_hint}"
    )
    usr_p = (
        f"Scenario: {scen_name} ({scen_id}). "
        f"Character: {name} ({rank}, class: {unit_type}, race: {race}, gender: {gender}). "
        f"Core archetype direction: {trait_seed}. Profile:"
    )
    bio = call_llm_raw(sys_p, usr_p, max_tokens=95, temp=0.75)
    if bio:
        return bio
    return trait_seed


def get_or_create_persona(info: dict) -> tuple[str, str]:
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_race = info.get("SP_RACE", "unknown")
    sp_gender = info.get("SP_GENDER", "male")
    sp_rank = info.get("SP_RANK", "REGULAR")
    scen_id = info.get("SCEN_ID", "default")
    scen_name = info.get("SCEN_NAME", "Battle")

    if sp_name == "Unnamed":
        return "", (
            f"nameless rank-and-file unit (class: {sp_type}, race: {sp_race}, gender: {sp_gender}). "
            "Adapt your voice dynamically to your nature: if you are mindless undead, beast, or construct, "
            "speak in broken rasps, growls, or hollow echoes fitting your anatomy (e.g., skeletons have no flesh or breath); "
            "if sentient, speak plainly like a common soldier."
        )

    if sp_rank in ("LEADER", "HERO"):
        db_key = f"VIP::{sp_id}::{sp_name}"
    else:
        db_key = f"{scen_id}::{sp_id}::{sp_name}"

    if db_key not in personas:
        if sp_rank in ("LEADER", "HERO"):
            print(f"   [VIP Lore] Generating persistent profile for {sp_name} ({sp_rank})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_gender, sp_rank, scen_id, scen_name)
        else:
            trait = random.choice(ARCHETYPES)
        personas[db_key] = {
            "name": sp_name,
            "type": sp_type,
            "race": sp_race,
            "gender": sp_gender,
            "rank": sp_rank,
            "persona": trait
        }
        save_json(PERSONAS_FILE, personas)
        print(f"   [Persona: {sp_name} | {sp_rank}] {trait}")
    else:
        if personas[db_key].get("type") != sp_type:
            personas[db_key]["type"] = sp_type
            save_json(PERSONAS_FILE, personas)

    return db_key, personas[db_key]["persona"]


def cleanup_fallen_soldier(info: dict):
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_rank = info.get("SP_RANK", "REGULAR")
    scen_id = info.get("SCEN_ID", "default")
    db_key = f"{scen_id}::{sp_id}::{sp_name}"
    if sp_rank == "REGULAR" and db_key in personas:
        del personas[db_key]
        save_json(PERSONAS_FILE, personas)
        print(f"   [Memory] Regular soldier {sp_name} fell and was removed from active roster.")


def parse_payload(payload: str) -> dict:
    data = {}
    for chunk in payload.split("|"):
        if ":" in chunk:
            k, v = chunk.split(":", 1)
            data[k.strip()] = v.strip()
    return data


def get_hp_ratio(hp_str: str) -> float:
    try:
        cur, mx = map(int, hp_str.split("/"))
        if mx > 0:
            return max(0.0, cur / mx)
    except Exception:
        pass
    return 1.0


def get_wound_note(hp_str: str) -> str:
    ratio = get_hp_ratio(hp_str)
    if 0 < ratio <= 0.30:
        return " [CONDITION: CRITICALLY WOUNDED AND BARELY STANDING! Speak through pain, rasps, or desperation—do not boast!]"
    elif 0 < ratio <= 0.65:
        return " [CONDITION: ALREADY WOUNDED AND BATTERED! Acknowledge the tough fight or your injuries.]"
    return ""


def get_tactical_flavor(info: dict, event: str) -> str:
    if event in ("DEATH", "LEVEL_UP"):
        return ""

    try:
        dmg_pct = int(info.get("DMG_PCT", "100"))
        sp_def = int(info.get("SP_DEF", "50"))
        tg_def = int(info.get("TG_DEF", "50"))
    except ValueError:
        return ""

    weapon = info.get("WEAPON", "weapon")
    wtype = info.get("WTYPE", "")
    sp_terrain = info.get("SP_TERRAIN", info.get("TERRAIN", "open ground"))
    tg_terrain = info.get("TG_TERRAIN", info.get("TERRAIN", "open ground"))
    hints = []

    if event == "DEFEND_LEADER":
        if dmg_pct <= 50:
            hints.append(f"The attacker's [{weapon}] ({wtype}) barely scratches your tough armor or body—mock their ineffective weapon!")
        elif dmg_pct >= 120:
            hints.append(f"The attacker's [{weapon}] ({wtype}) is dangerously effective against your kind—react to the real threat!")
        if sp_def >= 70 and random.random() < 0.65:
            hints.append(f"You hold strong defensive ground on your tile ({sp_terrain})—taunt them for trying to dislodge you!")
    else:
        if dmg_pct <= 50:
            hints.append(
                f"Your [{weapon}] ({wtype}) is heavily resisted by this enemy's body or armor—"
                "mention vividly how your blows glance off, get stuck, or pass harmlessly through (no numbers/game terms)!"
            )
        elif dmg_pct <= 70 and random.random() < 0.45:
            hints.append(
                f"This enemy resists your [{weapon}] ({wtype})—briefly note their tough hide or armor."
            )
        elif dmg_pct >= 130:
            hints.append(
                f"Your [{weapon}] ({wtype}) is devastatingly effective against this foe—"
                "vividly describe crushing bones, burning flesh, or shattering their weakness (no numbers/game terms)!"
            )
        elif dmg_pct >= 120 and random.random() < 0.50:
            hints.append(
                f"Your [{weapon}] ({wtype}) strikes a clear weakness on this foe."
            )

        if sp_def <= 30 and random.random() < 0.65:
            hints.append(
                f"YOU are standing on terrible terrain ({sp_terrain}) that hinders your footing or mount—"
                "complain about YOUR OWN bad footing/terrain, NOT the enemy's!"
            )
        elif tg_def >= 70 and random.random() < 0.55:
            hints.append(
                f"THE ENEMY is standing on {tg_terrain} which gives them great cover—"
                f"comment on the enemy taking cover in {tg_terrain} (do NOT confuse it with your own tile {sp_terrain})!"
            )

    if not hints:
        return ""
    chosen = random.choice(hints)
    return f" [TACTICAL CONTEXT: {chosen}]"


def should_leader_defend_speak(info: dict) -> tuple[bool, str]:
    scen_id = info.get("SCEN_ID", "default")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Leader")
    tg_rank = info.get("TG_RANK", "REGULAR")
    turn = info.get("TURN", "1")
    hp_ratio = get_hp_ratio(info.get("SP_HP", "1/1"))

    key = f"{scen_id}::{sp_id}::{sp_name}"
    st = leader_state.setdefault(key, {
        "first_hit": False,
        "thresh_65": False,
        "thresh_30": False,
        "last_turn_spoken": "",
        "hits_since_last": 0
    })

    st["hits_since_last"] += 1

    if not st["first_hit"]:
        st["first_hit"] = True
        st["last_turn_spoken"] = turn
        st["hits_since_last"] = 0
        return True, "first hit in battle"

    if tg_rank in ("HERO", "LEADER"):
        st["last_turn_spoken"] = turn
        st["hits_since_last"] = 0
        return True, f"challenged by {tg_rank}"

    if hp_ratio <= 0.30 and not st["thresh_30"]:
        st["thresh_30"] = True
        st["thresh_65"] = True
        st["last_turn_spoken"] = turn
        st["hits_since_last"] = 0
        return True, "HP dropped below 30%"

    if hp_ratio <= 0.65 and not st["thresh_65"]:
        st["thresh_65"] = True
        st["last_turn_spoken"] = turn
        st["hits_since_last"] = 0
        return True, "HP dropped below 65%"

    if st["last_turn_spoken"] != turn and st["hits_since_last"] >= 3:
        st["last_turn_spoken"] = turn
        st["hits_since_last"] = 0
        return True, "periodic boss retort (every 3rd hit on new turn)"

    return False, f"boss cooldown (hits since last: {st['hits_since_last']}, HP: {int(hp_ratio * 100)}%)"


def build_reply(info: dict) -> str:
    event = info.get("EVENT", "ATTACK")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_race = info.get("SP_RACE", "unknown")
    sp_gender = info.get("SP_GENDER", "male")
    sp_rank = info.get("SP_RANK", "REGULAR")
    sp_lvl = info.get("SP_LVL", "1")
    sp_hp = info.get("SP_HP", "?/?")

    tg_name = info.get("TG_NAME", "Unnamed")
    tg_type = info.get("TG_TYPE", "Unit")
    tg_race = info.get("TG_RACE", "unknown")
    tg_gender = info.get("TG_GENDER", "male")
    tg_rank = info.get("TG_RANK", "REGULAR")
    tg_hp = info.get("TG_HP", "?/?")

    scen_id = info.get("SCEN_ID", "unknown")
    scen_name = info.get("SCEN_NAME", "Battle")
    weapon = info.get("WEAPON", "weapon")
    tod = info.get("TOD", "day")
    sp_terrain = info.get("SP_TERRAIN", info.get("TERRAIN", "open ground"))
    tg_terrain = info.get("TG_TERRAIN", info.get("TERRAIN", "open ground"))
    turn = info.get("TURN", "1")

    _, persona = get_or_create_persona(info)
    hero_scen_key = f"{scen_id}::{sp_id}"
    wound_note = "" if event in ("DEATH", "LEVEL_UP") else get_wound_note(sp_hp)
    tactical_note = get_tactical_flavor(info, event)

    if event == "LEVEL_UP":
        if sp_rank in ("LEADER", "HERO"):
            style_rule = (
                f"YOU JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "Deliver a triumphant, inspiring speech (2-3 sentences, 25-38 words) in first person: "
                "celebrate your newfound strength, rally your troops, and swear victory!"
            )
            tokens_limit = 190
        else:
            style_rule = (
                f"YOU JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "Deliver one vivid, proud exclamation (10-16 words) in first person about growing stronger in battle."
            )
            tokens_limit = 95
    elif event == "DEATH":
        style_rule = (
            "YOU JUST TOOK A FATAL BLOW AND ARE DYING! You are collapsing and CANNOT fight back or kill the enemy! "
            "Deliver your final dying words (10-18 words): a death rattle, a curse upon your killer, or a farewell to comrades."
        )
        tokens_limit = 110
    elif event == "DEFEND_LEADER":
        angle = random.choice(DEFEND_LEADER_ANGLES)
        style_rule = (
            f"ROLE: DEFENDING ARMY LEADER standing on [{sp_terrain}]. {tg_name} ({tg_type}, standing on [{tg_terrain}]) is attacking you right now with [{weapon}]! "
            f"{angle} Write 2-3 sentences (25-36 words) in first person. "
            "Do NOT claim you attacked first; respond to their incoming strike!"
        )
        tokens_limit = 185
    else:
        if tg_rank == "LEADER":
            angle = random.choice(BOSS_STRIKE_ANGLES)
            style_rule = (
                f"ROLE: ATTACKER standing on [{sp_terrain}], STRIKING THE ENEMY LEADER ({tg_name}, standing on [{tg_terrain}]) WITH YOUR [{weapon}]! "
                f"{angle} Write 2-3 sentences (25-40 words) in first person. "
                "Remember: YOU are the one initiating the attack right now!"
            )
            tokens_limit = 200
        elif sp_rank == "LEADER":
            style_rule = (
                f"ROLE: ATTACKING ARMY LEADER standing on [{sp_terrain}], striking a rank-and-file foe ({tg_type}, on [{tg_terrain}]) with your [{weapon}]. "
                "Deliver a commanding, authoritative warlord remark (2 sentences, 18-28 words) in first person—do NOT call the regular soldier a 'commander' or 'leader'!"
            )
            tokens_limit = 150
        elif sp_rank == "HERO":
            is_epic = (not config["hero_epic_once"] or hero_scen_key not in hero_spoken_epic)
            if is_epic:
                hero_spoken_epic.add(hero_scen_key)
                style_rule = (
                    f"ROLE: ATTACKER (NAMED OFFICER) on [{sp_terrain}], charging at {tg_name} ({tg_type}, on [{tg_terrain}]) with your [{weapon}]! "
                    "This is your spotlight moment: deliver a vivid, dramatic commander speech (2-3 sentences, 25-38 words) in first person, "
                    "rallying nearby soldiers or issuing a bold battle cry!"
                )
                tokens_limit = 190
            else:
                style_rule = (
                    f"ROLE: ATTACKER (VETERAN OFFICER) on [{sp_terrain}], striking {tg_name} ({tg_type}, on [{tg_terrain}]) with your [{weapon}]. "
                    "Deliver a punchy, confident tactical remark (12-18 words) in first person."
                )
                tokens_limit = 105
        else:
            style_rule = (
                f"ROLE: ATTACKER (REGULAR SOLDIER) on [{sp_terrain}], striking {tg_name} ({tg_type}, on [{tg_terrain}]) with your [{weapon}]. "
                "Deliver ONE short, lively, gritty battle cry (7-12 words) strictly from your perspective as the attacker."
            )
            tokens_limit = 80

    lang = config.get("language", "English")
    custom_style = ""
    if config.get("custom_style_prompt"):
        custom_style = f"5. ADDITIONAL STYLE / TONE REQUIREMENT: {config['custom_style_prompt']}.\n"

    system_prompt = (
        f"Do not output reasoning or plans. Write ONLY the character's spoken dialogue in {lang}. "
        "You voice characters in the medieval fantasy tactics game Battle for Wesnoth.\n"
        "RULES:\n"
        "1. Speak STRICTLY in first person as 'SPEAKING NOW'. Match grammatical gender to SPEAKING NOW's gender!\n"
        "2. Match vocal mannerisms strictly to the speaker's nature and intellect: civilized, articulate beings speak in clean speech without animalistic growls, snarls, or written onomatopoeia, whereas feral beasts, mindless undead, monstrous brutes, and savage tribes may punctuate speech with guttural roars, bone-rattles, or hisses.\n"
        f"3. {style_rule}\n"
        "4. FORBIDDEN: Do not use modern anachronisms, game-mechanic percentages, quotation marks, or asterisks. Never mix up your own terrain with the opponent's terrain! NEVER copy sentence templates or vocal tics from 'Recent lines'—vary your vocabulary and sentence structure!\n"
        f"{custom_style}"
    )

    history_block = ""
    if recent_lines:
        history_block = "\nRecent lines in this battle (STRICTLY AVOID REPEATING THESE PHRASES OR VOCAL TICS): " + " | ".join(recent_lines)

    if event == "LEVEL_UP":
        opponent_block = "OPPONENT: None (self advancement)"
    elif event == "DEFEND_LEADER":
        opponent_block = (
            f"INCOMING ATTACKER: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, gender: {tg_gender}, "
            f"standing on: {tg_terrain}, HP: {tg_hp}) attacking you with [{weapon}]"
        )
    else:
        opponent_block = (
            f"DEFENDING TARGET: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, gender: {tg_gender}, "
            f"standing on: {tg_terrain}, HP: {tg_hp}) | Your attacking weapon: [{weapon}]"
        )

    user_prompt = (
        f"Mission context: scenario '{scen_name}' (ID: {scen_id}), turn {turn}, time of day: {tod}\n"
        f"Event: {event}\n"
        f"SPEAKING NOW (YOUR ROLE): {sp_name} (rank: {sp_rank}, level: {sp_lvl}, class: {sp_type}, race: {sp_race}, gender: {sp_gender}, "
        f"your tile terrain: {sp_terrain}, HP: {sp_hp}){wound_note}{tactical_note}\n"
        f"YOUR PERSONALITY & VOICE: {persona}\n"
        f"{opponent_block}"
        f"{history_block}\n"
        f"Direct spoken line in {lang}:"
    )

    reply = call_llm_raw(system_prompt, user_prompt, max_tokens=tokens_limit, temp=0.90)

    if reply:
        recent_lines.append(reply)
    return reply


print("\nConfiguration active! Waiting for combat or level-ups in Wesnoth...\n")
last_id = None

while True:
    try:
        if os.path.exists(PERSIST_FILE):
            with open(PERSIST_FILE, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            match = re.search(r'request="(ID:(\d+)\|[^"]+)"', content)
            if match:
                payload = match.group(1)
                req_id = match.group(2)

                if req_id != last_id:
                    last_id = req_id
                    info = parse_payload(payload)

                    event = info.get("EVENT", "ATTACK")
                    sp_rank = info.get("SP_RANK", "REGULAR")
                    tg_rank = info.get("TG_RANK", "REGULAR")

                    sp = f"{info.get('SP_NAME')} [{sp_rank}] ({info.get('SP_TYPE')})"
                    tg = f"{info.get('TG_NAME')} [{tg_rank}] ({info.get('TG_TYPE')})"
                    print(f"\n[{event} ID:{req_id}] {sp} -> {tg}")

                    if event == "DEFEND_LEADER":
                        if not config["leader_defend_reply"]:
                            stats["skipped"] += 1
                            ai_reply = ""
                        else:
                            allow, reason = should_leader_defend_speak(info)
                            if not allow:
                                stats["skipped"] += 1
                                print(f"-> [Skipped: {reason}] (Spoken: {stats['spoken']}, Skipped: {stats['skipped']})")
                                ai_reply = ""
                            else:
                                print(f"-> [Leader Trigger: {reason}]")
                                ai_reply = build_reply(info)
                                stats["spoken"] += 1
                                print(f"-> Line ({stats['spoken']}): {ai_reply}")
                    elif event == "LEVEL_UP" and not config["level_up_reply"]:
                        stats["skipped"] += 1
                        ai_reply = ""
                    else:
                        if event == "DEATH":
                            chance = 100 if sp_rank in ("LEADER", "HERO") else config["regular_death_chance"]
                        elif event == "LEVEL_UP" or sp_rank == "LEADER" or tg_rank == "LEADER":
                            chance = 100
                        else:
                            chance = config["hero_chance"] if sp_rank == "HERO" else config["regular_chance"]

                        if random.randint(1, 100) > chance:
                            stats["skipped"] += 1
                            print(f"-> [Skipped by {chance}% chance] (Spoken: {stats['spoken']}, Skipped: {stats['skipped']})")
                            ai_reply = ""
                        else:
                            ai_reply = build_reply(info)
                            stats["spoken"] += 1
                            print(f"-> Line ({stats['spoken']}): {ai_reply}")

                        if event == "DEATH":
                            cleanup_fallen_soldier(info)

                    wml_out = f'[reply]\n\tid="{req_id}"\n\ttext="{ai_reply}"\n[/reply]\n'
                    with open(TMP_FILE, "w", encoding="utf-8") as f:
                        f.write(wml_out)
                    os.replace(TMP_FILE, REPLY_FILE)
    except Exception as e:
        print("Loop error:", e)

    time.sleep(0.1)
