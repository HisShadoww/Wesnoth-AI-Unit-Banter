import time
import os
import re
import json
import random
import platform
import threading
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
MATRIX_FILE = os.path.join(ADDON_DIR, "scenario_matrix.json")
CONFIG_FILE = os.path.join(ADDON_DIR, "bridge_config.json")

DEFAULT_CONFIG = {
    "llm_url": "http://localhost:1234/v1/chat/completions",
    "model": "",
    "api_key": "",
    "generation_mode": "realtime",  # realtime | dynamic_pool | static_pack
    "pool_detail": "fast",  # fast | balanced | full
    "language": "English",
    "regular_chance": 45,
    "hero_chance": 75,
    "regular_death_chance": 65,
    "hero_epic_once": True,
    "leader_defend_reply": True,
    "level_up_reply": True,
    "custom_style_prompt": "",
    "use_archetypes": False,
    "debug_mode": False,
}

MODE_LABELS = {
    "realtime": "1. Real-time (live per strike)",
    "smart_pool": "2. Smart Pool (background pre-gen + auto-refill & offline fallback)"
}


recent_lines = deque(maxlen=10)
unit_recent_lines = {}
hero_spoken_epic = set()
leader_state = {}
stats = {"spoken": 0, "skipped": 0, "cached": 0}
matrix_lock = threading.Lock()
file_lock = threading.Lock()
inflight_batches = set()
live_busy = threading.Event()
prewarm_gen = 0

ARCHETYPES = [
    "boastful brawler who loves showing off in front of the ranks and exaggerating exploits",
    "grumpy veteran constantly complaining about the weather, mud, commanders, and lack of rest",
    "grim cynic with dark humor who greets every danger with a wry smirk",
    "hot-headed, reckless daredevil charging straight into the thick of battle",
    "cold-blooded professional who speaks curtly, practically, and strictly to the point",
    "nervous rookie talking loudly to hype themselves up and hide shaking knees",
    "proud warrior fiercely devoted to their clan, kin, and martial duty",
    "sarcastic mocker who loves ridiculing enemies' appearance and clumsiness",
    "superstitious soldier seeing bad omens and curses in every shadow",
    "battle-hardened mercenary always thinking about coin, loot, and surviving until payday",
    "zealous crusader treating every skirmish as a sacred trial of honor and light",
    "laconic stoic who speaks in heavy, fatalistic metaphors about fate, steel, and dust"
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
    with file_lock:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = f"{path}.{threading.get_ident()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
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


def ask_mode(current_mode: str) -> str:
    print("\nSelect Generation Mode:")
    print("  [1] Real-time  (live LLM call per strike — max improvisation & target awareness)")
    print("  [2] Smart Pool (instant 0s playback, background pre-gen, auto-refill & offline fallback)")
    mapping = {"1": "realtime", "2": "smart_pool"}
    cur_num = "1" if current_mode == "realtime" else "2"
    while True:
        raw = input(f"Choice [1/2, Enter = {cur_num}]: ").strip()
        if raw == "":
            return current_mode
        if raw in mapping:
            return mapping[raw]
        print("Please enter 1 or 2.")


def ask_pool_detail(current_detail: str) -> str:
    print("\nSelect Scenario Pre-gen Detail Level:")
    print("  [1] Fast     (~80 cells: Leaders + universal attacks, deaths & level-ups — ready in minutes)")
    print("  [2] Balanced (~250 cells: Fast + Heroes + top 4 map terrains)")
    print("  [3] Full     (1000+ cells: Balanced + EVERY single terrain tile on the map)")
    mapping = {"1": "fast", "2": "balanced", "3": "full"}
    cur_num = {"fast": "1", "balanced": "2", "full": "3"}.get(current_detail, "1")
    while True:
        raw = input(f"Choice [1/2/3, Enter = {cur_num}]: ").strip()
        if raw == "":
            return current_detail
        if raw in mapping:
            return mapping[raw]
        print("Please enter 1, 2, or 3.")


def clear_file_interactive(filepath: str, label: str, extra_warn: str):
    print()
    print("!!! WARNING !!!")
    print(f"This will permanently delete: {filepath}")
    print(extra_warn)
    confirm = input("Type DELETE in all caps to confirm (or press Enter to cancel): ").strip()
    if confirm == "DELETE":
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                print(f"-> {label} permanently deleted.")
            except Exception as e:
                print(f"-> Error deleting {label}: {e}")
        else:
            print(f"-> {label} does not exist yet (nothing to delete).")
    else:
        print(f"-> Deletion cancelled. {label} kept.")


def setup_config() -> dict:
    saved = load_json(CONFIG_FILE, None)
    cfg = {**DEFAULT_CONFIG, **(saved if isinstance(saved, dict) else {})}
    if not saved:
        save_json(CONFIG_FILE, cfg)

    while True:
        p_data = load_json(PERSONAS_FILE, {})
        p_cnt = len(p_data) if isinstance(p_data, dict) else 0
        m_data = load_json(MATRIX_FILE, {})
        m_cnt = sum(len(v) for v in m_data.get("pools", {}).values()) if isinstance(m_data, dict) else 0

        style_txt = cfg["custom_style_prompt"] if cfg["custom_style_prompt"] else "default"
        model_txt = cfg["model"] if cfg["model"] else "auto"
        mode_short = cfg["generation_mode"]

        print("\n=== Settings Menu ===")
        arch_txt = "Presets" if cfg.get("use_archetypes", False) else "AI-Gen"
        print(f"  [1] Language & Style       ({cfg['language']} | Style: {style_txt} | Persona: {arch_txt})")
        print(f"  [2] Talk Chances & Pacing  (Reg: {cfg['regular_chance']}% | Hero: {cfg['hero_chance']}% | Death: {cfg['regular_death_chance']}% | Epic: {'Once' if cfg['hero_epic_once'] else 'All'})")
        print(f"  [3] Combat Triggers        (Boss Retorts: {'Yes' if cfg['leader_defend_reply'] else 'No'} | Level-Up: {'Yes' if cfg['level_up_reply'] else 'No'} | Debug: {'Yes' if cfg['debug_mode'] else 'No'})")
        print(f"  [4] LLM & Generation Mode  (Mode: {mode_short} | Model: {model_txt} | Key: {mask_key(cfg['api_key'])})")
        print("-" * 68)
        print(f"  [D] Reset defaults | [C] Clear personas ({p_cnt}) | [S] Clear scenario cache ({m_cnt} lines)")
        choice = input("Select [1-4], [D/C/S], or press [Enter] to Save & Start Bridge: ").strip().lower()

        if choice == "":
            save_json(CONFIG_FILE, cfg)
            return cfg
        elif choice == "1":
            cfg["language"] = ask_str("Dialogue language (e.g. English, Russian, German)", cfg["language"])
            cfg["custom_style_prompt"] = ask_str("Custom style / tone (e.g. 'grimdark', 'dry humor')", cfg["custom_style_prompt"])
            cfg["use_archetypes"] = ask_bool("Use preset archetypes for regular units (No = unique AI-generated personality per unit)?", cfg.get("use_archetypes", False))
            save_json(CONFIG_FILE, cfg)
        elif choice == "2":
            cfg["regular_chance"] = ask_int("Talk chance for regular soldiers (0-100%)", cfg["regular_chance"])
            cfg["hero_chance"] = ask_int("Talk chance for officers / HERO units (0-100%)", cfg["hero_chance"])
            cfg["regular_death_chance"] = ask_int("Death speech chance for regular soldiers (0-100%)", cfg["regular_death_chance"])
            cfg["hero_epic_once"] = ask_bool("Limit long HERO speeches to 1st attack per scenario + vs Leaders?", cfg["hero_epic_once"])
            save_json(CONFIG_FILE, cfg)
        elif choice == "3":
            cfg["leader_defend_reply"] = ask_bool("Should Leaders retort when attacked in defense?", cfg["leader_defend_reply"])
            cfg["level_up_reply"] = ask_bool("Generate triumph speech when a unit levels up?", cfg["level_up_reply"])
            cfg["debug_mode"] = ask_bool("Enable verbose Debug logs in console (pool progress & timings)?", cfg["debug_mode"])
            save_json(CONFIG_FILE, cfg)
        elif choice == "4":
            cfg["generation_mode"] = ask_mode(cfg["generation_mode"])
            if cfg["generation_mode"] == "smart_pool":
                cfg["pool_detail"] = ask_pool_detail(cfg.get("pool_detail", "fast"))
            cfg["llm_url"] = ask_str("LLM API URL (local or cloud OpenAI-compatible)", cfg["llm_url"])
            cfg["model"] = ask_str("Model name (optional for LM Studio, required for cloud APIs)", cfg["model"])
            cfg["api_key"] = ask_str("API Key (leave empty for local LM Studio / Ollama)", cfg["api_key"], display_override=mask_key(cfg["api_key"]))
            save_json(CONFIG_FILE, cfg)
        elif choice == "d":
            cfg = DEFAULT_CONFIG.copy()
            save_json(CONFIG_FILE, cfg)
            print("-> All settings reset to defaults.")
        elif choice == "c":
            clear_file_interactive(
                PERSONAS_FILE,
                "Unit personas database",
                "All saved soldier archetypes and persistent Hero/Leader dossiers will be wiped across ALL campaigns!"
            )
        elif choice == "s":
            clear_file_interactive(
                MATRIX_FILE,
                "Scenario pre-generated cache",
                "All pre-generated / cached battle lines in scenario_matrix.json will be wiped!"
            )
print("=== AI Unit Banter Bridge v4.1.3 for Battle for Wesnoth ===")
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
        MATRIX_FILE = os.path.join(ADDON_DIR, "scenario_matrix.json")
        CONFIG_FILE = os.path.join(ADDON_DIR, "bridge_config.json")

config = setup_config()
personas = load_json(PERSONAS_FILE, {})
matrix_db = load_json(MATRIX_FILE, {"pools": {}, "meta": {}})


def write_wml_reply(req_id: str, text: str):
    mode = config.get("generation_mode", "realtime")
    wml_out = f'[reply]\n\tid="{req_id}"\n\ttext="{text}"\n\tmode="{mode}"\n[/reply]\n'
    for attempt in range(5):
        try:
            with open(TMP_FILE, "w", encoding="utf-8") as f:
                f.write(wml_out)
            os.replace(TMP_FILE, REPLY_FILE)
            return
        except PermissionError:
            time.sleep(0.02)
    with open(REPLY_FILE, "w", encoding="utf-8") as f:
        f.write(wml_out)


for old_file in (PERSIST_FILE, REPLY_FILE):
    if os.path.exists(old_file):
        try:
            with open(old_file, "w", encoding="utf-8") as f:
                f.write("")
        except Exception:
            pass

write_wml_reply("0", "")



def clean_line(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ").strip()


def call_llm_raw(system_prompt: str, user_prompt: str, max_tokens: int = 180, temp: float = 0.85, quiet: bool = False) -> str:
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
    if "4315" in url_lower or "player2" in url_lower:
        headers["player2-game-key"] = "01a236e7-dbdc-73b2-ba53-0ba03e942661"
    if config.get("api_key"):
        headers["Authorization"] = f"Bearer {config['api_key']}"

    req = urllib.request.Request(
        config["llm_url"],
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content.strip()
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        print(f"LLM API HTTP {e.code}: {e.reason} | Body: {err_body}")
        return ""
    except Exception as e:
        print(f"LLM API error: {e}")
        return ""


def generate_vip_persona(name: str, unit_type: str, race: str, gender: str, rank: str, lvl: str, scen_id: str, scen_name: str) -> str:
    style_hint = f" Style / tone requirement: {config['custom_style_prompt']}." if config.get("custom_style_prompt") else ""
    existing_profiles = [
        v.get("persona", "")
        for v in personas.values()
        if isinstance(v, dict) and v.get("persona")
    ]
    avoid_hint = ""
    if existing_profiles:
        avoid_hint = f" Make this character's personality distinctly different from these recent units: {' | '.join(existing_profiles[-6:])}."

    seed_hint = ""
    if config.get("use_archetypes", False):
        seed_hint = f" Core archetype direction (adapt to level {lvl}): {random.choice(VIP_TRAIT_SEEDS)}."

    sys_p = (
        "CRITICAL: Output ONLY the final 1-sentence character profile directly. Do NOT think aloud, plan, or use reasoning blocks. "
        "Write a very short, original roleplay profile (strictly 1 sentence, under 22 words) "
        "for a Battle for Wesnoth unit based on its race, class, name, and experience level (level 0-1 = rookie/apprentice, level 2 = seasoned fighter, level 3+ = elite veteran): "
        "if sapient (including mounted riders like Wolf Riders or Knights—always describe the sapient rider, NEVER the mount!), describe a vivid, grounded personality, temperament, and speaking style fitting their rank and class in a tactical medieval fantasy game (avoid overly pacifist traits unless the class is a healer; do NOT mention specific weapons, since actual gear varies); "
        f"if a non-sapient beast, insect, monster, or mindless undead, describe ONLY its primal instincts and animal sounds (no human traits).{style_hint}{avoid_hint}"
    )
    usr_p = (
        f"Scenario: {scen_name} ({scen_id}). "
        f"Unit: {name} (rank: {rank}, level: {lvl}, class: {unit_type}, race: {race}, gender: {gender.upper()})."
        f"{seed_hint} Original 1-sentence profile:"
    )
    raw_res = call_llm_raw(sys_p, usr_p, max_tokens=500,temp=0.95)
    bio = clean_line(raw_res)

    return bio if bio else random.choice(VIP_TRAIT_SEEDS)



def evolve_persona_on_levelup(old_trait: str, name: str, old_type: str, new_type: str, new_lvl: str, race: str, gender: str, rank: str) -> str:
    if not old_trait:
        return ""
    if "nervous rookie" in old_trait:
        return next((a for a in ARCHETYPES if "cold-blooded" in a), old_trait)
    if old_trait in ARCHETYPES:
        return old_trait

    sys_p = (
        "CRITICAL: Output ONLY the final 1-sentence updated profile directly. Do NOT think aloud, plan, or use reasoning blocks. "
        "Update a Battle for Wesnoth character's 1-sentence profile (under 22 words) "
        "after they survived combat and advanced in rank (level 2 = seasoned fighter, level 3+ = elite veteran). "
        "STRICTLY PRESERVE their original core flaw, quirk, humor, or speech habit—do NOT turn nervous or quirky characters into generic 'confident stoic veterans'; "
        "instead, adapt their existing quirk to their new rank and class without inventing specific weapon names (if non-sapient beast/monster, reflect only greater ferocity and size)."
    )
    usr_p = (
        f"Character: {name} ({rank}, race: {race}, gender: {gender.upper()}), promoted from [{old_type}] to [{new_type}] (now level {new_lvl}). "
        f"Previous profile: {old_trait}. Evolved 1-sentence profile:"
    )
    evolved = clean_line(call_llm_raw(sys_p, usr_p, max_tokens=500, temp=0.75))
    return evolved if evolved else old_trait

def get_or_create_persona(info: dict, skip_vip_llm: bool = False) -> tuple[str, str]:
    event = info.get("EVENT", "ATTACK")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_race = info.get("SP_RACE", "unknown")
    sp_gender = info.get("SP_GENDER", "male")
    sp_rank = info.get("SP_RANK", "REGULAR")
    sp_lvl = info.get("SP_LVL", "1")
    scen_id = info.get("SCEN_ID", "default")
    scen_name = info.get("SCEN_NAME", "Battle")

    if sp_name == "Unnamed":
        return "", (
            f"nameless rank-and-file unit (class: {sp_type}, race: {sp_race}, gender: {sp_gender.upper()}). "
            "Adapt your voice strictly to your biological nature: mindless undead, beasts, or constructs use ONLY broken rasps, hisses, or growls (no human speech); "
            "sentient soldiers speak plainly."
        )

    db_key = f"VIP::{sp_id}::{sp_name}" if sp_rank in ("LEADER", "HERO") else f"UNIT::{sp_id}::{sp_name}"

    if db_key not in personas:
        if sp_name == "Unnamed" and sp_rank != "LEADER":
            return db_key, ""
        if sp_rank in ("LEADER", "HERO"):
            if skip_vip_llm:
                return db_key, ""
            print(f"   [VIP Lore] Generating persistent profile for {sp_name} ({sp_rank})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_gender, sp_rank, sp_lvl, scen_id, scen_name)
        elif not config.get("use_archetypes", False):
            if skip_vip_llm or config.get("generation_mode") != "realtime":
                return db_key, ""
            if event == "DEATH":
                return db_key, ""
            print(f"   [Unit Lore] Generating profile for {sp_name} ({sp_type})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_gender, sp_rank, sp_lvl, scen_id, scen_name)
        else:
            trait = random.choice(ARCHETYPES)
        personas[db_key] = {
            "name": sp_name, "type": sp_type, "race": sp_race,
            "gender": sp_gender, "rank": sp_rank, "persona": trait
        }
        save_json(PERSONAS_FILE, personas)
        print(f"   [Persona: {sp_name} | {sp_rank}] {trait}")
    elif personas[db_key].get("type") != sp_type:
        old_type = personas[db_key].get("type", "Unit")
        old_trait = personas[db_key].get("persona", "")
        personas[db_key]["type"] = sp_type
        if old_trait and (sp_rank in ("LEADER", "HERO") or random.random() < 0.75):
            new_trait = evolve_persona_on_levelup(old_trait, sp_name, old_type, sp_type, sp_lvl, sp_race, sp_gender, sp_rank)
            if new_trait != old_trait:
                debug_log(f"Persona Before [{sp_name} ({old_type})]: {old_trait}")
                personas[db_key]["persona"] = new_trait
                print(f"   [Persona Evolved: {sp_name} -> {sp_type}] {new_trait}")
        save_json(PERSONAS_FILE, personas)

    return db_key, personas[db_key]["persona"]



def cleanup_fallen_soldier(info: dict):
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_rank = info.get("SP_RANK", "REGULAR")
    scen_id = info.get("SCEN_ID", "default")
    db_key = f"UNIT::{sp_id}::{sp_name}"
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


def get_archetype_tag(persona_desc: str) -> str:
    if not config.get("use_archetypes", False):
        return "free"
    exact_map = {
        ARCHETYPES[0]: "boastful",
        ARCHETYPES[1]: "grumpy",
        ARCHETYPES[2]: "cynic",
        ARCHETYPES[3]: "reckless",
        ARCHETYPES[4]: "professional",
        ARCHETYPES[5]: "grumpy",
        ARCHETYPES[6]: "boastful",
        ARCHETYPES[7]: "cynic",
        ARCHETYPES[8]: "grumpy",
        ARCHETYPES[9]: "cynic",
        ARCHETYPES[10]: "reckless",
        ARCHETYPES[11]: "professional",
    }
    return exact_map.get(persona_desc, "professional")




def build_pool_key(scen_id: str, event: str, unit_type: str, gender: str, arch_tag: str, terrain: str = "") -> str:
    if event in ("DEATH", "LEVEL_UP"):
        return f"GLOBAL::{event}::{unit_type}::{gender}::{arch_tag}"
    return f"GLOBAL::{event}::{unit_type}::{gender}::{arch_tag}::{terrain}"


def build_vip_pool_key(scen_id: str, event: str, sp_id: str, sp_name: str) -> str:
    return f"{scen_id}::VIP::{event}::{sp_id}::{sp_name}"


def generate_batch_lines(meta: dict, count: int = 3, avoid: list[str] = None) -> list[str]:
    res = generate_mega_batch([("single", meta)], count=count, avoid_map={"single": avoid or []})
    return res.get("single", [])


def generate_mega_batch(batch_items: list[tuple[str, dict]], count: int = 3, avoid_map: dict = None) -> dict[str, list[str]]:
    if not batch_items:
        return {}
    lang = config.get("language", "English")
    style = f" Style requirement: {config['custom_style_prompt']}." if config.get("custom_style_prompt") else ""
    avoid_map = avoid_map or {}

    specs = []
    for key, meta in batch_items:
        ev = meta["event"]
        u_type = meta["unit_type"]
        race = meta["race"]
        gender = meta["gender"].upper()
        terrain = meta.get("terrain", "")
        sp_name = meta.get("sp_name", "")
        sp_rank = meta.get("sp_rank", "REGULAR")

        if ev == "LEVEL_UP":
            if sp_rank in ("LEADER", "HERO"):
                task = (
                    f"grand, triumphant level-up speeches (2-3 sentences, 25-38 words) upon advancing to {u_type}, rallying allies and swearing victory—"
                    "or terrifying predatory roars/screeches and raw dominance (8-14 words, NO human speech) if non-sapient beast/monster"
                )
            else:
                task = (
                    f"vivid, proud level-up battle cries (1-2 sentences, 14-22 words) upon advancing to {u_type}—"
                    "or triumphant predatory roars/screeches and raw surge of strength (6-12 words, NO human speech) if non-sapient beast/monster"
                )
        elif ev == "DEATH":
            if sp_rank in ("LEADER", "HERO"):
                task = "dramatic, memorable final words (2 sentences, 20-32 words) upon taking a fatal blow—or dying animal/monster sounds if non-sapient"
            else:
                task = "vivid final dying breaths (8-16 words) matching your biological nature—final words/curse if sapient, or dying animal/undead sounds and pain if non-sapient (NO human speech for beasts/corpses)"
        elif ev == "DEFEND_LEADER":
            loc = f" while holding ground on {terrain}" if terrain else ""
            task = f"commanding, dramatic leader retorts (2-3 sentences, 25-38 words) when struck in battle{loc}—displaying authority, wrath, or aristocratic disdain"
        else:
            loc = f" while fighting on {terrain}" if (terrain and terrain != "ANY") else ""
            if sp_rank in ("LEADER", "HERO"):
                task = (
                    f"epic, dramatic commander battle speeches (2-3 sentences, 25-40 words){loc} "
                    "while striking an enemy (refer to the opponent generically as 'foe', 'wretch', or 'enemy'—never assume every target is a mage or the main villain)"
                )
            else:
                task = (
                    f"lively, expressive combat lines (1-2 sentences, 12-20 words){loc} "
                    "reflecting your weapon/fighting style and personality (no specific names, never assume the target is a boss)"
                )

        who = (
            f"{sp_name} ({sp_rank}, class: {u_type}, race: {race}, gender: {gender})"
            if sp_name else
            f"a {gender} soldier of class [{u_type}] and race [{race}]"
        )
        av = avoid_map.get(key)
        av_str = f" | Avoid: {' / '.join(av[-3:])}" if av else ""
        p_txt = (
            f"personality [{meta['persona_desc']}], "
            if meta.get("persona_desc") else
            "give each of the 3 lines a DISTINCT angle or temperament strictly matching their biological nature (if sapient soldier: varied personalities; if beast/zombie: varied primal instincts/sounds), "
        )
        specs.append(f'- Key "{key}": voice {who}, {p_txt}write {count} rich, distinct {task}.{av_str}')


    sys_p = (
        f"Output ONLY a valid JSON object mapping each requested Key to an array of {count} distinct strings in {lang}. "
        "No markdown fences, no commentary.\n"
        f"You voice characters in the medieval fantasy tactics game Battle for Wesnoth.{style}\n"
        "RULES:\n"
        "1. Speak strictly in first person, matching each speaker's grammatical gender.\n"
        "2. BIOLOGICAL REALISM: Civilized beings speak cleanly in first person without animal growls. "
        "Feral beasts, giant insects/arachnids/cephalopods (scorpions, spiders, bats, tentacles, sea monsters), and mindless zombies (Walking Corpse, Soulless) CANNOT speak human words—instead, write a vivid, atmospheric 1-sentence stage direction describing their physical movement, predatory instinct, or creature sound (e.g., tentacles lashing from the dark water, chitinous mandibles clicking, a wet rattling gasp). "
        "Sentient undead (Skeletons, Ghosts, Ghouls, Liches) MAY utter grim, chilling 5-10 word threats or death rattles in first person.\n"
        "3. Make lines vivid, theatrical, and full of personality—never generic or dry. When a terrain is given, weave it naturally into 1-2 lines without forcing it into every single line.\n"
        f"4. Inflect all terrain and weapon names naturally according to {lang} grammar (no raw uninflected nouns), no quotation marks inside strings, no asterisks, no game stats."
    )
    usr_p = (
        f"Context: Battle for Wesnoth tactical combat. Generate {count} expressive, unique lines per Key in {lang}:\n"
        + "\n".join(specs)
    )

    tokens = 650
    raw = call_llm_raw(sys_p, usr_p, max_tokens=tokens, temp=0.92, quiet=True)
    if not raw:
        return {}

    raw_clean = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        obj = json.loads(raw_clean)
        if isinstance(obj, dict):
            out = {}
            for k, arr in obj.items():
                if isinstance(arr, list):
                    out[str(k)] = [clean_line(str(x)) for x in arr if str(x).strip()]
            return out
    except Exception:
        pass
    return {}


def debug_log(msg: str):
    if config.get("debug_mode"):
        print(f"   [DEBUG] {msg}")


def refill_pool_worker(pool_key: str, meta: dict):
    try:
        while live_busy.is_set():
            time.sleep(0.3)
        with matrix_lock:
            existing = list(matrix_db.get("pools", {}).get(pool_key, []))
        t0 = time.time()
        fresh = generate_batch_lines(meta, count=3, avoid=existing)
        if fresh:
            with matrix_lock:
                pools = matrix_db.setdefault("pools", {})
                used_map = matrix_db.setdefault("used", {})
                pools[pool_key] = fresh[:3]
                used_map.pop(pool_key, None)
                matrix_db.setdefault("meta", {})[pool_key] = meta
                snapshot = json.loads(json.dumps(matrix_db))
            save_json(MATRIX_FILE, snapshot)
            debug_log(f"Refilled '{pool_key}' (+{len(fresh)} fresh lines in {time.time() - t0:.1f}s)")
    finally:
        with matrix_lock:
            inflight_batches.discard(pool_key)



def schedule_refill(pool_key: str, meta: dict):
    with matrix_lock:
        if pool_key in inflight_batches:
            return
        inflight_batches.add(pool_key)
    threading.Thread(target=refill_pool_worker, args=(pool_key, meta), daemon=True).start()


def prewarm_scenario_worker(passport: dict, gen_id: int):
    mode = config.get("generation_mode", "realtime")
    scen_id = passport.get("SCEN_ID", "default")
    scen_name = passport.get("SCEN_NAME", "Battle")
    # Use ALL terrains from the scenario map (global pool reuses them across the whole game!)
    terrains = [t.strip() for t in passport.get("TERRAINS", "").split(",") if t.strip()]
    if not terrains:
        terrains = ["Grassland", "Forest", "Hills"]

    units = []
    for item in passport.get("UNITS", "").split(";"):
        parts = item.strip().split("~")
        if len(parts) >= 3 and parts[0]:
            advs = [a for a in (parts[3].split("+") if len(parts) > 3 else []) if a]
            units.append((parts[0], parts[1], parts[2], advs))

    vips = []
    for item in passport.get("VIPS", "").split(";"):
        parts = item.strip().split("~")
        if len(parts) >= 6 and parts[0]:
            vips.append({"rank": parts[0], "id": parts[1], "name": parts[2], "type": parts[3], "race": parts[4], "gender": parts[5]})

    leader_only_types = {v["type"] for v in vips if v["rank"] == "LEADER"} - {
        u[0] for u in units if u[0] not in {v["type"] for v in vips}
    }

    tasks = []
    # 1. Priority 1: Army LEADERS
    if mode == "smart_pool":
        for v in vips:
            if v["rank"] != "LEADER":
                continue
            if gen_id != prewarm_gen:
                return
            _, v_persona = get_or_create_persona({
                "SP_ID": v["id"], "SP_NAME": v["name"], "SP_TYPE": v["type"],
                "SP_RACE": v["race"], "SP_GENDER": v["gender"], "SP_RANK": v["rank"],
                "SCEN_ID": scen_id, "SCEN_NAME": scen_name
            })
            for ev in ("ATTACK", "DEFEND_LEADER", "DEATH", "LEVEL_UP"):
                pk = build_vip_pool_key(scen_id, ev, v["id"], v["name"])
                tasks.append((pk, {
                    "scen_name": scen_name, "event": ev, "unit_type": v["type"], "race": v["race"],
                    "gender": v["gender"], "persona_desc": v_persona, "terrain": "",
                    "sp_name": v["name"], "sp_rank": "LEADER"
                }))

    # 2. Priority 2: Universal ANY attacks + DEATH + LEVEL_UP for all global units
    arch_pairs = [
        ("boastful", ARCHETYPES[0]),
        ("grumpy", ARCHETYPES[1]),
        ("cynic", ARCHETYPES[2]),
        ("reckless", ARCHETYPES[3]),
        ("professional", ARCHETYPES[4]),
    ]

    if not config.get("use_archetypes", False):
        arch_pairs = [("free", "")]

    for u_type, u_race, u_gender, adv_list in units:
        if u_type in leader_only_types:
            continue
        for a_tag, a_desc in arch_pairs:
            tasks.append((build_pool_key(scen_id, "ATTACK", u_type, u_gender, a_tag, "ANY"), {
                "scen_name": scen_name, "event": "ATTACK", "unit_type": u_type,
                "race": u_race, "gender": u_gender, "persona_desc": a_desc, "terrain": "ANY"
            }))
            tasks.append((build_pool_key(scen_id, "DEATH", u_type, u_gender, a_tag), {
                "scen_name": scen_name, "event": "DEATH", "unit_type": u_type,
                "race": u_race, "gender": u_gender, "persona_desc": a_desc
            }))
            for adv in adv_list[:2]:
                tasks.append((build_pool_key(scen_id, "LEVEL_UP", adv, u_gender, a_tag), {
                    "scen_name": scen_name, "event": "LEVEL_UP", "unit_type": adv,
                    "race": u_race, "gender": u_gender, "persona_desc": a_desc
                }))

    detail = config.get("pool_detail", "fast")

    # 3. Priority 3: Secondary HERO officers (included in balanced & full)
    if mode == "smart_pool" and detail in ("balanced", "full"):
        for v in vips:
            if v["rank"] != "HERO":
                continue
            if gen_id != prewarm_gen:
                return
            _, v_persona = get_or_create_persona({
                "SP_ID": v["id"], "SP_NAME": v["name"], "SP_TYPE": v["type"],
                "SP_RACE": v["race"], "SP_GENDER": v["gender"], "SP_RANK": v["rank"],
                "SCEN_ID": scen_id, "SCEN_NAME": scen_name
            })
            for ev in ("ATTACK", "DEATH", "LEVEL_UP"):
                pk = build_vip_pool_key(scen_id, ev, v["id"], v["name"])
                tasks.append((pk, {
                    "scen_name": scen_name, "event": ev, "unit_type": v["type"], "race": v["race"],
                    "gender": v["gender"], "persona_desc": v_persona, "terrain": "",
                    "sp_name": v["name"], "sp_rank": "HERO"
                }))

    # 4. Priority 4: Terrain variants (balanced = top 4 terrains, full = all terrains, fast = skip)
    if detail in ("balanced", "full"):
        target_terrains = terrains[:4] if detail == "balanced" else terrains
        for u_type, u_race, u_gender, _ in units:
            if u_type in leader_only_types:
                continue
            for a_tag, a_desc in arch_pairs:
                for ter in target_terrains:
                    tasks.append((build_pool_key(scen_id, "ATTACK", u_type, u_gender, a_tag, ter), {
                        "scen_name": scen_name, "event": "ATTACK", "unit_type": u_type,
                        "race": u_race, "gender": u_gender, "persona_desc": a_desc, "terrain": ter
                    }))


    pending = []
    skipped_cached = 0
    with matrix_lock:
        for pk, meta in tasks:
            if len(matrix_db.get("pools", {}).get(pk, [])) >= 3:
                skipped_cached += 1
            else:
                pending.append((pk, meta))

    CHUNK_SIZE = 1
    chunks = [pending[i:i + CHUNK_SIZE] for i in range(0, len(pending), CHUNK_SIZE)]
    print(f"[Scenario Pool] Pre-gen for '{scen_name}': {len(pending)} new cells queued ({skipped_cached} cached, {len(terrains)} terrains)...")

    done_cells = 0
    llm_ok = True
    for c_idx, chunk in enumerate(chunks, 1):
        if gen_id != prewarm_gen:
            debug_log(f"Stopping outdated pre-warm worker for '{scen_name}'.")
            return
        while live_busy.is_set():
            time.sleep(0.3)

        t0 = time.time()
        pk_single, meta_single = chunk[0]
        debug_log(f"Cell [{c_idx}/{len(chunks)}] generating -> {pk_single}")
        lines = generate_batch_lines(meta_single, count=3)

        if gen_id != prewarm_gen:
            return

        if lines:
            with matrix_lock:
                pools = matrix_db.setdefault("pools", {})
                metas = matrix_db.setdefault("meta", {})
                cur = pools.setdefault(pk_single, [])
                for ln in lines:
                    if ln not in cur:
                        cur.append(ln)
                metas[pk_single] = meta_single
                snapshot = json.loads(json.dumps(matrix_db))
            save_json(MATRIX_FILE, snapshot)
            done_cells += 1
            debug_log(f"Cell [{c_idx}/{len(chunks)}] saved +{len(lines)} lines in {time.time() - t0:.1f}s")
        else:
            llm_ok = False
            print("[Scenario Pool] LLM unreachable; pausing background worker (offline fallback active).")
            break

    # 5. Priority 5 (smart_pool): Refresh previously used lines if LLM is online
    if mode == "smart_pool" and llm_ok and gen_id == prewarm_gen:
        stale_items = []
        avoid_map = {}
        with matrix_lock:
            used_map = matrix_db.get("used", {})
            metas = matrix_db.get("meta", {})
            pools = matrix_db.get("pools", {})
            for pk, used_list in list(used_map.items()):
                if used_list and pk in metas and pk in pools:
                    stale_items.append((pk, metas[pk]))
                    avoid_map[pk] = list(pools[pk])

        if stale_items:
            print(f"[Static Pack] Refreshing {len(stale_items)} previously used cells...")
            refreshed = 0
            for s_idx, (pk, s_meta) in enumerate(stale_items, 1):
                if gen_id != prewarm_gen:
                    return
                while live_busy.is_set():
                    time.sleep(0.3)
                new_lines = generate_batch_lines(s_meta, count=3, avoid=avoid_map.get(pk))
                if not new_lines:
                    break
                with matrix_lock:
                    pools = matrix_db.setdefault("pools", {})
                    used_map = matrix_db.setdefault("used", {})
                    pools[pk] = new_lines[:3]
                    used_map.pop(pk, None)
                    refreshed += 1
                    snapshot = json.loads(json.dumps(matrix_db))
                save_json(MATRIX_FILE, snapshot)
                debug_log(f"Static refresh [{s_idx}/{len(stale_items)}] updated '{pk}'")
            print(f"[Static Pack] Refreshed {refreshed} used cells with fresh dialogue!")

    print(f"[Scenario Pool] Pre-generation complete for '{scen_name}' (+{done_cells} new cells ready)!")

def pop_from_pool(info: dict) -> tuple[str, bool]:
    event = info.get("EVENT", "ATTACK")
    scen_id = info.get("SCEN_ID", "default")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_gender = info.get("SP_GENDER", "male")
    sp_rank = info.get("SP_RANK", "REGULAR")
    sp_terrain = info.get("SP_TERRAIN", "Grassland")

    _, persona_desc = get_or_create_persona(info, skip_vip_llm=True)

    if sp_rank in ("LEADER", "HERO"):
        pk = build_vip_pool_key(scen_id, event, sp_id, sp_name)
    else:
        a_tag = get_archetype_tag(persona_desc)
        pk = build_pool_key(scen_id, event, sp_type, sp_gender, a_tag, sp_terrain)

    need_save = False
    refill_meta = None

    with matrix_lock:
        pools = matrix_db.get("pools", {})
        bucket = pools.get(pk, [])
        if not bucket and sp_rank == "HERO":
            a_tag = get_archetype_tag(persona_desc)
            fb_pk = build_pool_key(scen_id, event, sp_type, sp_gender, a_tag, "ANY")
            if pools.get(fb_pk):
                pk = fb_pk
                bucket = pools[fb_pk]

        if not bucket and sp_rank == "REGULAR" and event == "ATTACK":
            any_pk = build_pool_key(scen_id, "ATTACK", sp_type, sp_gender, get_archetype_tag(persona_desc), "ANY")
            if pools.get(any_pk):
                pk = any_pk
                bucket = pools[any_pk]

        if not bucket:
            return "", False

        used_map = matrix_db.setdefault("used", {})
        used_list = used_map.setdefault(pk, [])
        unused = [ln for ln in bucket if ln not in used_list]

        if unused:
            chosen = random.choice(unused)
            used_list.append(chosen)
            need_save = True
        else:
            # All lines used once — keep recycling smoothly even if LLM is offline
            chosen = random.choice(bucket)

        remaining_fresh = len([ln for ln in bucket if ln not in used_list])
        if remaining_fresh <= 1:
            refill_meta = matrix_db.get("meta", {}).get(pk)

    if need_save:
        with matrix_lock:
            snapshot = json.loads(json.dumps(matrix_db))
        save_json(MATRIX_FILE, snapshot)

    if refill_meta:
        schedule_refill(pk, refill_meta)

    return chosen, True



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
            hints.append(f"Your [{weapon}] ({wtype}) is heavily resisted by this enemy's body or armor—mention vividly how your blows glance off or get stuck!")
        elif dmg_pct <= 70 and random.random() < 0.45:
            hints.append(f"This enemy resists your [{weapon}] ({wtype})—briefly note their tough hide or armor.")
        elif dmg_pct >= 130:
            hints.append(f"Your [{weapon}] ({wtype}) is devastatingly effective against this foe—vividly describe crushing bones or shattering their weakness!")
        elif dmg_pct >= 120 and random.random() < 0.50:
            hints.append(f"Your [{weapon}] ({wtype}) strikes a clear weakness on this foe.")

        if sp_def <= 30 and random.random() < 0.65:
            hints.append(f"YOU are standing on terrible terrain ({sp_terrain}) that hinders your footing—complain about YOUR OWN bad footing!")
        elif tg_def >= 70 and random.random() < 0.55:
            hints.append(f"THE ENEMY is standing on {tg_terrain} which gives them great cover—comment on the enemy taking cover in {tg_terrain}!")

    return f" [TACTICAL CONTEXT: {random.choice(hints)}]" if hints else ""


def should_leader_defend_speak(info: dict) -> tuple[bool, str]:
    scen_id = info.get("SCEN_ID", "default")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Leader")
    tg_rank = info.get("TG_RANK", "REGULAR")
    turn = info.get("TURN", "1")
    hp_ratio = get_hp_ratio(info.get("SP_HP", "1/1"))

    key = f"{scen_id}::{sp_id}::{sp_name}"
    st = leader_state.setdefault(key, {
        "first_hit": False, "thresh_65": False, "thresh_30": False,
        "last_turn_spoken": "", "hits_since_last": 0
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


def build_realtime_reply(info: dict) -> str:
    live_busy.set()
    try:
        return _build_realtime_reply_inner(info)
    finally:
        live_busy.clear()


def _build_realtime_reply_inner(info: dict) -> str:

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

    # Skip heavy VIP lore generation when an enemy officer dies on the spot
    skip_vip = (event == "DEATH" and sp_rank in ("HERO", "LEADER"))
    db_key, persona = get_or_create_persona(info, skip_vip_llm=skip_vip)

    hero_scen_key = f"{scen_id}::{sp_id}"
    wound_note = "" if event in ("DEATH", "LEVEL_UP") else get_wound_note(sp_hp)
    tactical_note = get_tactical_flavor(info, event)

    if event == "LEVEL_UP":
        if sp_rank in ("LEADER", "HERO"):
            style_rule = (
                f"YOU JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "React according to your true biological nature: if sapient, deliver a triumphant, inspiring speech (2-3 sentences, 25-38 words) in first person, celebrating your strength and rallying troops; "
                "if a non-sapient beast, monster, or tentacle, write ONLY a vivid 1-sentence stage direction describing it growing larger, fiercer, and letting out a dominant roar/splash (10-16 words, NO spoken human words)!"
            )
            tokens_limit = 190
        else:
            style_rule = (
                f"YOU JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "React according to your true biological nature: if sapient, deliver one vivid, proud exclamation (10-16 words) in first person about growing stronger in battle; "
                "if a non-sapient beast, monster, or mindless zombie, write ONLY a vivid 1-sentence stage direction describing its surge of feral strength or terrifying transformation (8-14 words, NO spoken human words)!"
            )
            tokens_limit = 95
    elif event == "DEATH":
        if sp_rank in ("LEADER", "HERO"):
            style_rule = (
                f"YOU JUST TOOK A FATAL BLOW FROM YOUR ENEMY KILLER {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, wielding [{weapon}]) AND ARE DYING! "
                "You are collapsing and CANNOT fight back! CRITICAL: Do NOT repeat or paraphrase your own previous attack line from 'Recent lines'! "
                "If sapient, deliver grim, bitter, or defiant final words (2 sentences, 20-32 words) in first person fitting your personality (never politely praise or bless your enemy killer unless your persona is a saintly healer); "
                "if a non-sapient beast, monster, or tentacle, write ONLY a vivid 1-sentence stage direction describing its death throes and collapse (10-16 words, NO spoken human words)."
            )
            tokens_limit = 180
        else:
            style_rule = (
                f"YOU JUST TOOK A FATAL BLOW FROM YOUR ENEMY KILLER {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, wielding [{weapon}]) AND ARE DYING! "
                "You are collapsing and CANNOT fight back! CRITICAL: Do NOT repeat or paraphrase your own previous attack line OR copy the sentence structure/ending of recent death lines in 'Recent lines'! "
                "If sapient or sentient undead, utter bitter, defiant, or grim final dying words or a curse against your killer (7-14 words) in first person (never politely praise or bless your enemy); "
                "if a non-sapient beast, monster, or mindless zombie, write ONLY a vivid 1-sentence stage direction describing its death throes, fading rasp, or collapse (8-15 words, NO spoken human words)!"
            )
            tokens_limit = 110
    elif event == "DEFEND_LEADER":
        if config.get("use_archetypes", False):
            angle_hint = random.choice(DEFEND_LEADER_ANGLES)
        else:
            angle_hint = "React vividly and unpredictably—stay strictly true to your unique personality, reacting to the attacker, their weapon, and the flow of battle."
        style_rule = (
            f"ROLE: DEFENDING LEADER on [{sp_terrain}]. {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) is attacking you with [{weapon}]! "
            f"If sapient: {angle_hint} Write 2-3 sentences (25-36 words) in first person without claiming you attacked first. "
            "If a non-sapient beast, monster, or tentacle: write ONLY a vivid 1-sentence stage direction describing its savage counter-lunge, roar, or thrashing (10-16 words, NO spoken human words)!"
        )
        tokens_limit = 185
    else:
        if tg_rank == "LEADER":
            if config.get("use_archetypes", False):
                strike_hint = random.choice(BOSS_STRIKE_ANGLES)
            else:
                strike_hint = "Deliver a vivid, memorable 2-3 sentence challenge or retort aimed directly at the enemy leader—staying strictly true to your unique personality and current combat situation!"
            style_rule = (
                f"ROLE: ATTACKER on [{sp_terrain}], STRIKING THE ENEMY LEADER ({tg_name}, STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) WITH [{weapon}]! "
                f"If sapient: {strike_hint} Write 2-3 sentences (25-40 words) in first person. "
                "If a non-sapient beast, monster, or mindless undead: write ONLY a vivid 1-sentence stage direction describing its vicious attack, lunge, and creature sounds (8-15 words, NO spoken human words)!"
            )
            tokens_limit = 200
        elif sp_rank == "LEADER":
            style_rule = (
                f"ROLE: ATTACKING LEADER on [{sp_terrain}], striking {tg_type} (STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) with [{weapon}]. "
                "If sapient, deliver a commanding warlord remark (2 sentences, 18-28 words); "
                "if a non-sapient beast, monster, or tentacle, write ONLY a vivid 1-sentence stage direction describing its brutal strike and predatory sound (10-16 words, NO spoken human words)!"
            )
            tokens_limit = 150
        elif sp_rank == "HERO":
            is_epic = (not config["hero_epic_once"] or hero_scen_key not in hero_spoken_epic)
            if is_epic:
                hero_spoken_epic.add(hero_scen_key)
                style_rule = (
                    f"ROLE: ATTACKER (NOTABLE COMBATANT) on [{sp_terrain}], charging at {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) with [{weapon}]! "
                    "React vividly according to your true biological nature: if sapient, deliver a dramatic speech (2-3 sentences, 25-38 words); "
                    "if a non-sapient beast, monster, or tentacle, write ONLY a vivid 1-2 sentence stage direction describing its sudden strike, movement, and creature sounds (12-20 words, NO spoken human words)!"
                )
                tokens_limit = 190
            else:
                style_rule = (
                    f"ROLE: ATTACKER (VETERAN COMBATANT) on [{sp_terrain}], striking {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) with [{weapon}]. "
                    "If sapient, deliver a punchy tactical remark (12-18 words); if a non-sapient beast, monster, or tentacle, write ONLY a vivid 1-sentence stage direction describing its lunge, instinct, or sound (8-15 words, NO spoken human words)."
                )
                tokens_limit = 105
        else:
            style_rule = (
                f"ROLE: ATTACKER (REGULAR COMBATANT) on [{sp_terrain}], striking {tg_name} ({tg_type}, STRICT GENDER: {tg_gender.upper()}, on [{tg_terrain}]) with [{weapon}]. "
                "If sapient, deliver ONE short, lively battle cry (7-12 words) as the attacker; "
                "if a non-sapient beast, monster, or mindless undead, write ONLY a vivid 1-sentence stage direction describing its physical action, instinct, or creature sound (8-14 words, NO spoken human words)!"
            )
            tokens_limit = 80


    lang = config.get("language", "English")
    custom_style = f"5. ADDITIONAL STYLE / TONE REQUIREMENT: {config['custom_style_prompt']}.\n" if config.get("custom_style_prompt") else ""

    tokens_limit = max(tokens_limit, 450)
    system_prompt = (
        f"Do not output reasoning or plans. Write ONLY the character's spoken line or creature action description in {lang}. "
        "You voice characters and narrate non-sapient creatures in the medieval fantasy tactics game Battle for Wesnoth.\n"
        "RULES:\n"
        f"1. For sapient beings and sentient undead, speak STRICTLY in first person as 'SPEAKING NOW', matching YOUR grammatical gender ({sp_gender.upper()}) and addressing the opponent strictly by THEIR stated gender ({tg_gender.upper()}). For non-sapient beasts, monsters, and mindless zombies, write a brief third-person stage direction instead of speech.\n"
        "2. BIOLOGICAL REALISM: Civilized beings speak cleanly in first person without animal growls. "
        "Feral beasts, giant insects/arachnids/cephalopods (scorpions, spiders, bats, tentacles, sea monsters), and mindless zombies (Walking Corpse, Soulless) CANNOT speak human words—instead, write a vivid, atmospheric 1-sentence stage direction describing their physical movement, predatory instinct, or creature sound (e.g., tentacles lashing from the dark water, chitinous mandibles clicking, a wet rattling gasp). "
        "Sentient undead (Skeletons, Ghosts, Ghouls, Liches) MAY utter grim, chilling 5-10 word threats or death rattles in first person.\n"
        f"3. {style_rule}\n"
        f"4. FORBIDDEN: Do not use modern anachronisms, game-mechanic percentages, quotation marks, or asterisks. Use natural {lang} grammar, never mix up your own terrain with the opponent's terrain, and avoid repeating 'Recent lines'.\n"
        f"{custom_style}"
    )

    history_block = "\nRecent lines in this battle (STRICTLY AVOID REPEATING): " + " | ".join(recent_lines) if recent_lines else ""

    if event == "LEVEL_UP":
        opponent_block = "OPPONENT: None (self advancement)"
    elif event == "DEFEND_LEADER":
        opponent_block = (
            f"INCOMING ATTACKER: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, STRICT GENDER: {tg_gender.upper()}, "
            f"standing on: {tg_terrain}, HP: {tg_hp}) attacking you with [{weapon}]"
        )
    else:
        opponent_block = (
            f"DEFENDING TARGET: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, STRICT GENDER: {tg_gender.upper()}, "
            f"standing on: {tg_terrain}, HP: {tg_hp}) | Your attacking weapon: [{weapon}]"
        )
    my_prev = unit_recent_lines.get(db_key, []) if db_key else []
    self_history_block = "\nYour own previous lines in this battle (DO NOT repeat or reuse the same phrasing): " + " | ".join(my_prev) if my_prev else ""
    history_block = "\nRecent lines in this battle (STRICTLY AVOID REPEATING): " + " | ".join(recent_lines) if recent_lines else ""


    user_prompt = (
        f"Mission context: scenario '{scen_name}' (ID: {scen_id}), turn {turn}, time of day: {tod}\n"
        f"Event: {event}\n"
        f"SPEAKING NOW (YOUR ROLE): {sp_name} (rank: {sp_rank}, level: {sp_lvl}, class: {sp_type}, race: {sp_race}, STRICT GENDER: {sp_gender.upper()}, "
        f"your tile terrain: {sp_terrain}, HP: {sp_hp}){wound_note}{tactical_note}\n"
        f"{f'YOUR PERSONALITY & VOICE: {persona}' + chr(10) if persona else ''}"
        f"{opponent_block}"
        f"{history_block}"
        f"{self_history_block}\n"
        f"Line in {lang} (spoken dialogue, or third-person stage direction if non-sapient creature):"
    )


    reply = clean_line(call_llm_raw(system_prompt, user_prompt, max_tokens=tokens_limit, temp=0.90))
    if reply:
        recent_lines.append(reply)
        if db_key:
            unit_recent_lines.setdefault(db_key, deque(maxlen=2)).append(reply)
    return reply

print(f"\nConfiguration active [{MODE_LABELS.get(config['generation_mode'])}]! Waiting for Wesnoth...\n")
last_id = None

while True:
    req_id = None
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
                    mode = config.get("generation_mode", "realtime")

                    if event == "INIT_SCENARIO":
                        scen_id = info.get("SCEN_ID", "default")
                        scen_name = info.get("SCEN_NAME", "Battle")
                        print(f"\n[INIT_SCENARIO ID:{req_id}] Scenario '{scen_name}' ({scen_id}) loaded.")
                        write_wml_reply(req_id, "")
                        if mode == "smart_pool":
                            prewarm_gen += 1
                            threading.Thread(target=prewarm_scenario_worker, args=(info, prewarm_gen), daemon=True).start()
                        continue

                    if event == "INSPECT":
                        sp_id = info.get("SP_ID", "unknown")
                        sp_name = info.get("SP_NAME", "Unnamed")
                        sp_rank = info.get("SP_RANK", "REGULAR")
                        scen_id = info.get("SCEN_ID", "default")
                        db_key = f"VIP::{sp_id}::{sp_name}" if sp_rank in ("LEADER", "HERO") else f"UNIT::{sp_id}::{sp_name}"
                        if db_key in personas and personas[db_key].get("persona"):
                            desc = personas[db_key]["persona"]
                        elif not config.get("use_archetypes", False) and config.get("generation_mode") == "realtime":
                            _, desc = get_or_create_persona(info)
                        else:
                            desc = "No persona assigned yet (unit has not spoken in combat)."
                        write_wml_reply(req_id, desc)
                        continue


                    sp_rank = info.get("SP_RANK", "REGULAR")
                    tg_rank = info.get("TG_RANK", "REGULAR")
                    sp = f"{info.get('SP_NAME')} [{sp_rank}] ({info.get('SP_TYPE')})"
                    tg = f"{info.get('TG_NAME')} [{tg_rank}] ({info.get('TG_TYPE')})"
                    print(f"\n[{event} ID:{req_id}] {sp} -> {tg}")

                    ai_reply = ""

                    if event == "DEFEND_LEADER":
                        if not config["leader_defend_reply"]:
                            stats["skipped"] += 1
                        else:
                            allow, reason = should_leader_defend_speak(info)
                            if not allow:
                                stats["skipped"] += 1
                                print(f"-> [Skipped: {reason}] (Spoken: {stats['spoken']}, Skipped: {stats['skipped']})")
                            else:
                                print(f"-> [Leader Trigger: {reason}]")
                                if mode == "realtime":
                                    ai_reply = build_realtime_reply(info)
                                else:
                                    ai_reply, _ = pop_from_pool(info)

                                if ai_reply:
                                    stats["spoken"] += 1
                                    print(f"-> Line ({stats['spoken']}): {ai_reply}")
                                else:
                                    stats["skipped"] += 1
                                    print("-> [Skipped: pool cell still warming up - zero delay]")

                    elif event == "LEVEL_UP" and not config["level_up_reply"]:
                        stats["skipped"] += 1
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
                        else:
                            if mode == "realtime":
                                ai_reply = build_realtime_reply(info)
                            else:
                                ai_reply, found = pop_from_pool(info)
                                if not found:
                                    print("-> [Skipped: pool cell still warming up - zero delay]")

                            if ai_reply:
                                stats["spoken"] += 1
                                print(f"-> Line ({stats['spoken']}): {ai_reply}")
                            else:
                                stats["skipped"] += 1

                        if event == "DEATH":
                            cleanup_fallen_soldier(info)

                    write_wml_reply(req_id, ai_reply)
    except Exception as e:
        write_wml_reply(req_id, "")
        print("Loop error:", e)

    time.sleep(0.1)
