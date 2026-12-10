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
    "max_tokens": 1500,
    "generation_mode": "realtime",  # realtime | dynamic_pool | static_pack
    "context_level": "full",  # lite | balanced | full | deep_rp
    "display_mode": "dialog",  # dialog | floating | hybrid
    "deep_rp_sentences": 5,
    "pool_detail": "fast",  # fast | balanced | full
    "language": "English",
    "regular_chance": 45,
    "hero_chance": 75,
    "regular_death_chance": 65,
    "hero_epic_once": True,
    "leader_defend_reply": True,
    "level_up_reply": True,
    "commander_turn_mode": "dynamic",  # off | dynamic | every_turn
    "custom_style_prompt": "",
    "use_archetypes": False,
    "debug_mode": False,

}

MODE_LABELS = {
    "realtime": "1. Real-time (live per strike)",
    "smart_pool": "2. Smart Pool (background pre-gen + auto-refill & offline fallback)"
}


recent_lines = deque(maxlen=0)
unit_recent_lines = {}
last_strike_line = {}
hero_spoken_epic = set()
TURN_SITUATIONS = ("ADVANTAGE", "PRESSURE", "LOSSES", "REINFORCE", "STALEMATE")

leader_state = {}
commander_turn_cd = {}
recent_vip_deaths = []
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

ALLOWED_TRAITS = {
    "strong", "quick", "resilient", "intelligent", "healthy",
    "weak", "slow", "fearless", "dim", "aged", "dexterous", "loyal"
}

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


def ask_int(prompt: str, default_val: int, min_val: int = 0, max_val: int = 100) -> int:
    while True:
        raw = input(f"{prompt} [Enter = {default_val}]: ").strip()
        if raw == "":
            return default_val
        if raw.isdigit() and min_val <= int(raw) <= max_val:
            return int(raw)
        print(f"Please enter a whole number between {min_val} and {max_val}.")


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

def ask_display_mode(current_disp: str) -> str:
    print("\nSelect In-Game Display Style:")
    print("  [1] Dialog Popup    (classic portrait dialogue window — pauses for reading)")
    print("  [2] Floating + Chat (non-blocking text above unit's head + full line in chat log)")
    print("  [3] Floating Only   (non-blocking text above unit's head without chat messages)")
    print("  [4] Chat Only       (full line in chat log only — clean map, no popups)")
    print("  [5] Hybrid          (floating + chat for regular soldiers; portrait popup for Leaders, Heroes, Deaths & Level-Ups)")
    mapping = {"1": "dialog", "2": "floating_chat", "3": "floating", "4": "chat", "5": "hybrid"}
    cur_num = {"dialog": "1", "floating_chat": "2", "floating": "3", "chat": "4", "hybrid": "5"}.get(current_disp, "1")
    while True:
        raw = input(f"Choice [1-5, Enter = {cur_num}]: ").strip()
        if raw == "":
            return current_disp
        if raw in mapping:
            return mapping[raw]
        print("Please enter a number from 1 to 5.")


def ask_commander_turn_mode(current_mode: str) -> str:
    print("\nSelect Commander End-of-Turn Commentary Mode:")
    print("  [1] Off         (commanders speak only during direct combat)")
    print("  [2] Dynamic     (commanders react on major losses, kills, heavy bruising, or big recruits — with cooldown)")
    print("  [3] Every Round (one unified council exchange at the end of each full round covering all sides)")
    print("  [4] Every Turn  (visible commanders exchange remarks at the end of every single side's turn)")
    mapping = {"1": "off", "2": "dynamic", "3": "every_round", "4": "every_turn"}
    cur_num = {"off": "1", "dynamic": "2", "every_round": "3", "every_turn": "4"}.get(current_mode, "2")
    while True:
        raw = input(f"Choice [1-4, Enter = {cur_num}]: ").strip()
        if raw == "":
            return current_mode
        if raw in mapping:
            return mapping[raw]
        print("Please enter 1, 2, 3, or 4.")



def ask_context_level(current_level: str) -> str:
    print("\nSelect Prompt Context Level (Token / Depth Usage):")
    print("  [1] Lite     (~250-340 tok / ~110 tok per pool line — compact prompts, max token saver + boss retorts)")
    print("  [2] Balanced (~350-480 tok / ~135 tok per pool line — full dossiers & wounds, skips resistance/tile math)")
    print("  [3] Full     (~520-650 tok / ~195 tok per pool line — maximum tactical detail, resistances & short lore)")
    print("  [4] Deep-RP  (Full tactics + rich multi-sentence backstories & motives for every soldier)")
    mapping = {"1": "lite", "2": "balanced", "3": "full", "4": "deep_rp"}
    cur_num = {"lite": "1", "balanced": "2", "full": "3", "deep_rp": "4"}.get(current_level, "3")
    while True:
        raw = input(f"Choice [1/2/3/4, Enter = {cur_num}]: ").strip()
        if raw == "":
            return current_level
        if raw in mapping:
            return mapping[raw]
        print("Please enter 1, 2, 3, or 4.")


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
        disp_short = cfg.get("display_mode", "dialog")
        cmd_short = cfg.get("commander_turn_mode", "dynamic")
        print(f"  [3] Combat Triggers & UI   (Display: {disp_short} | TurnSum: {cmd_short} | Boss Retorts: {'Yes' if cfg['leader_defend_reply'] else 'No'} | LvlUp: {'Yes' if cfg['level_up_reply'] else 'No'})")
        ctx_short = cfg.get("context_level", "full")
        if ctx_short == "deep_rp":
            ctx_short = f"deep_rp ({cfg.get('deep_rp_sentences', 5)} sent.)"
        print(f"  [4] LLM & Generation Mode  (Mode: {mode_short} | Ctx: {ctx_short} | Model: {model_txt} | MaxTok: {cfg.get('max_tokens', 500)} | Key: {mask_key(cfg['api_key'])})")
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
            cfg["regular_chance"] = ask_int("Talk chance for regular soldiers (0-100%, 0 = skip in Smart Pool)", cfg["regular_chance"])
            cfg["hero_chance"] = ask_int("Talk chance for officers / HERO units (0-100%, 0 = skip in Smart Pool)", cfg["hero_chance"])
            cfg["regular_death_chance"] = ask_int("Death speech chance for regular soldiers (0-100%, 0 = skip in Smart Pool)", cfg["regular_death_chance"])
            cfg["hero_epic_once"] = ask_bool("Limit long HERO speeches to 1st attack per scenario + vs Leaders?", cfg["hero_epic_once"])
            save_json(CONFIG_FILE, cfg)
        elif choice == "3":
            cfg["display_mode"] = ask_display_mode(cfg.get("display_mode", "dialog"))
            cfg["commander_turn_mode"] = ask_commander_turn_mode(cfg.get("commander_turn_mode", "dynamic"))
            cfg["leader_defend_reply"] = ask_bool("Should Leaders retort when attacked in defense?", cfg["leader_defend_reply"])
            cfg["level_up_reply"] = ask_bool("Generate triumph speech when a unit levels up? (No = skip in Smart Pool)", cfg["level_up_reply"])
            cfg["debug_mode"] = ask_bool("Enable verbose Debug logs in console (pool progress & timings)?", cfg["debug_mode"])
            save_json(CONFIG_FILE, cfg)
        elif choice == "4":
            cfg["generation_mode"] = ask_mode(cfg["generation_mode"])
            if cfg["generation_mode"] == "smart_pool":
                cfg["pool_detail"] = ask_pool_detail(cfg.get("pool_detail", "fast"))
            cfg["context_level"] = ask_context_level(cfg.get("context_level", "full"))
            if cfg["context_level"] == "deep_rp":
                cfg["deep_rp_sentences"] = ask_int("Deep-RP backstory length in sentences (2+, default = 5)", cfg.get("deep_rp_sentences", 5), min_val=2, max_val=999)
            cfg["llm_url"] = ask_str("LLM API URL (local or cloud OpenAI-compatible)", cfg["llm_url"])
            cfg["model"] = ask_str("Model name (optional for LM Studio, required for cloud APIs)", cfg["model"])
            cfg["api_key"] = ask_str("API Key (leave empty for local LM Studio / Ollama)", cfg["api_key"], display_override=mask_key(cfg["api_key"]))
            cfg["max_tokens"] = ask_int("Max tokens ceiling per reply (100-4000, higher for reasoning models)", cfg.get("max_tokens", 500), min_val=100, max_val=4000)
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

print("=== AI Unit Banter Bridge v4.6.0 for Battle for Wesnoth ===")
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
    disp = config.get("display_mode", "dialog")
    wml_out = f'[reply]\n\tid="{req_id}"\n\ttext="{text}"\n\tmode="{mode}"\n\tdisplay="{disp}"\n[/reply]\n'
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
    text = re.sub(r"\[(?:Note|OOC):.*?\]", "", text, flags=re.IGNORECASE | re.DOTALL)
    if "---" in text:
        parts = [p.strip() for p in text.split("---") if p.strip()]
        for p in parts:
            if not re.match(r"^(?:I'll provide|Here is|This follows|Note:)", p, flags=re.IGNORECASE):
                text = p
                break
    return text.replace('"', "'").replace("*", "").replace("\n", " ").strip()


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
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        debug_log(f"Usage: {data.get('usage')} | finish: {data.get('choices', [{}])[0].get('finish_reason')}")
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


def generate_vip_persona(name: str, unit_type: str, race: str, gender: str, rank: str, lvl: str, scen_id: str, scen_name: str, traits: str = "") -> str:
    lang = config.get("language", "English")
    style_hint = f" Style / tone requirement: {config['custom_style_prompt']}." if config.get("custom_style_prompt") else ""
    ctx_level = config.get("context_level", "full")
    clean_traits = [t.strip().lower() for t in traits.split(",") if t.strip().lower() in ALLOWED_TRAITS]
    debug_log(f"Traits for {name}: {clean_traits}")

    seed_hint = ""
    if config.get("use_archetypes", False):
        seed_hint = f" Core direction: {random.choice(VIP_TRAIT_SEEDS)}."

    rider_note = ""
    if any(w in unit_type.lower() for w in ("rider", "knight", "goblin pillager", "cavalry", "lancer", "dragoon", "horseman", "chocobone")):
        rider_note = " (NOTE: this is a SAPIENT RIDER mounted on a beast—describe the sapient rider's personality, NEVER the mount!)"

    if ctx_level == "lite":
        traits_short = f" Traits: {', '.join(clean_traits)}." if clean_traits else ""
        sys_p = (
            f"Output ONLY 1 short roleplay sentence in {lang} (under 18 words, no reasoning) for a Battle for Wesnoth unit "
            f"(if mounted, describe ONLY the rider; if non-sapient beast/zombie, describe ONLY primal instincts).{style_hint}"
        )
        usr_p = f"{name} ({rank}, lvl {lvl}, {unit_type}, {race}, {gender.upper()}){rider_note}.{traits_short}{seed_hint} Profile:"
    elif ctx_level == "deep_rp":
        s_cnt = config.get("deep_rp_sentences", 5)
        existing_summaries = [
            v.get("persona", "").split(".")[0].strip()
            for v in list(personas.values())[-4:]
            if isinstance(v, dict) and v.get("persona")
        ]
        avoid_hint = ""
        if existing_summaries:
            avoid_hint = f" Avoid repeating backgrounds or motifs already used by recent units: {' | '.join(existing_summaries)}."

        lvl_trait_rule = (
            "Reflect their youth or inexperience in how they view this war."
            if str(lvl) in ("0", "1") else
            "Show how surviving past campaigns has shaped their outlook."
        )
        traits_hint = (
            f" Inherent traits: {', '.join(clean_traits)} (weave subtly into their physique, habits, or mindset without listing stat names. {lvl_trait_rule})"
            if clean_traits else ""
        )

        sys_p = (
            "CRITICAL: Output ONLY the final character backstory directly as plain paragraphs—NO titles, NO markdown headers (#), NO thinking aloud, NO reasoning blocks. "
            f"Write a rich, immersive roleplay backstory (roughly {s_cnt} sentences) in {lang} for a Battle for Wesnoth unit, "
            "focusing deeply on WHY they are here on this battlefield rather than just their current combat gear: "
            "if sapient (including mounted riders like Wolf Riders or Knights—always describe the sapient rider, NEVER the mount!), freely invent their origins, life before the war, and the core personal reason or conviction driving them to fight—grounded naturally in their race, culture, and rank (do NOT mention specific weapons, since gear changes; you may also include any defining worldview, quirk, habit, or quiet simplicity that makes them feel like a real person); "
            f"if a non-sapient beast, insect, monster, or mindless undead, write ONLY 1-2 sentences describing its primal instincts, hunting territory, and animal sounds (no human backstory).{style_hint}{avoid_hint}"
        )
        usr_p = (
            f"Scenario: {scen_name} ({scen_id}). "
            f"Unit: {name} (rank: {rank}, level: {lvl}, class: {unit_type}, race: {race}, gender: {gender.upper()}){rider_note}."
            f"{traits_hint}{seed_hint} Deep backstory & personal motive:"
        )
    else:
        existing_profiles = [
            v.get("persona", "")
            for v in personas.values()
            if isinstance(v, dict) and v.get("persona")
        ]
        avoid_hint = ""
        if existing_profiles:
            avoid_hint = f" Make this character's personality distinctly different from these recent units: {' | '.join(existing_profiles[-6:])}."

        lvl_trait_rule = (
            "Show how these traits naturally shape their temperament, outlook, or demeanor at this early stage of their career."
            if str(lvl) in ("0", "1") else
            "Reflect how experience has honed these traits."
        )
        traits_hint = (
            f" Inherent traits: {', '.join(clean_traits)} (subtly weave into their temperament or build without listing stat names. {lvl_trait_rule})"
            if clean_traits else ""
        )

        sys_p = (
            "CRITICAL: Output ONLY the final 1-sentence character profile directly. Do NOT think aloud, plan, or use reasoning blocks. "
            f"Write a very short, original roleplay profile in {lang} (strictly 1 sentence, under 22 words) "
            "for a Battle for Wesnoth unit based on its race, class, name, traits, and experience level (level 0-1 = rookie/apprentice, level 2 = seasoned fighter, level 3+ = elite veteran): "
            "if sapient (including mounted riders like Wolf Riders or Knights—always describe the sapient rider, NEVER the mount!), describe a vivid, grounded personality, temperament, and speaking style fitting their rank and class in a tactical medieval fantasy game (avoid overly pacifist traits unless the class is a healer; do NOT mention specific weapons, since actual gear varies); "
            f"if a non-sapient beast, insect, monster, or mindless undead, describe ONLY its primal instincts and animal sounds (no human traits).{style_hint}{avoid_hint}"
        )
        usr_p = (
            f"Scenario: {scen_name} ({scen_id}). "
            f"Unit: {name} (rank: {rank}, level: {lvl}, class: {unit_type}, race: {race}, gender: {gender.upper()}){rider_note}."
            f"{traits_hint}{seed_hint} Original 1-sentence profile:"
        )

    bio_tokens = max(config.get("max_tokens", 500), config.get("deep_rp_sentences", 5) * 45) if ctx_level == "deep_rp" else config.get("max_tokens", 500)
    raw_res = call_llm_raw(sys_p, usr_p, max_tokens=bio_tokens, temp=0.95)
    bio = clean_line(raw_res)

    return bio if bio else random.choice(VIP_TRAIT_SEEDS)



def evolve_persona_on_levelup(old_trait: str, name: str, old_type: str, new_type: str, new_lvl: str, race: str, gender: str, rank: str, is_amla: bool = False) -> str:
    if not old_trait:
        return ""
    if "nervous rookie" in old_trait:
        return next((a for a in ARCHETYPES if "cold-blooded" in a), old_trait)
    if old_trait in ARCHETYPES:
        return old_trait

    lang = config.get("language", "English")
    is_deep = (config.get("context_level") == "deep_rp") or (len(old_trait.split()) > 35)
    s_cnt = config.get("deep_rp_sentences", 5)
    if is_deep:
        sys_p = (
            "CRITICAL: Output ONLY the final updated backstory directly. Do NOT think aloud, plan, or use reasoning blocks. "
            f"Rewrite a Battle for Wesnoth character's backstory in {lang} (roughly {s_cnt} sentences) "
            "to reflect their promotion after surviving combat (level 2 = seasoned fighter, level 3+ = elite veteran). "
            "Preserve their original homeland, past life, and personal reason for fighting ('why they are here'), while showing how surviving bloodshed has deepened their resolve, hardened their outlook, or reshaped their purpose in their new rank (do NOT invent specific weapon names)."
        )
        usr_p = (
            f"Character: {name} ({rank}, race: {race}, gender: {gender.upper()}), promoted from [{old_type}] to [{new_type}] (now level {new_lvl}). "
            f"Previous backstory: {old_trait}. Evolved backstory:"
        )
        evo_tokens = max(config.get("max_tokens", 500), s_cnt * 45)
    else:
        sys_p = (
            "CRITICAL: Output ONLY the final 1-sentence updated profile directly. Do NOT think aloud, plan, or use reasoning blocks. "
            f"Rewrite a Battle for Wesnoth character's 1-sentence profile in {lang} (under 22 words) "
            "to reflect a noticeable evolution after surviving combat and advancing in rank (level 2 = seasoned fighter, level 3+ = elite veteran). "
            "Keep a recognizable thread of their original personality quirk or speech habit, but visibly show how battle experience has sharpened their confidence, tactics, or authority in their new class (do NOT invent specific weapon names; if non-sapient beast/monster, reflect greater ferocity and size)."
        )
        adv_desc = (
            f"seasoned max-level veteran [{new_type}] (level {new_lvl}) who just survived another grueling series of battles (AMLA—no rank change, deeper battle-hardening)"
            if is_amla else
            f"promoted from [{old_type}] to [{new_type}] (now level {new_lvl})"
        )
        usr_p = (
            f"Character: {name} ({rank}, race: {race}, gender: {gender.upper()}), {adv_desc}. "
            f"Previous profile: {old_trait}. Evolved 1-sentence profile:"
        )
        evo_tokens = config.get("max_tokens", 500)
    evolved = clean_line(call_llm_raw(sys_p, usr_p, max_tokens=evo_tokens, temp=0.75))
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
    sp_traits = info.get("SP_TRAITS", "")
    scen_id = info.get("SCEN_ID", "default")
    scen_name = info.get("SCEN_NAME", "Battle")

    if sp_name == "Unnamed":
        return "", (
            f"nameless unit (rank: {sp_rank}, class: {sp_type}, race: {sp_race}, gender: {sp_gender.upper()}). "
            "Strictly respect biological realism regardless of rank: if a non-sapient beast, monster, or mindless undead (even with HERO/LEADER rank), use ONLY third-person animal sounds and physical actions (NO words, NO internal thoughts); "
            "if sentient, speak in first person."
        )


    is_vip = sp_rank in ("LEADER", "HERO")
    db_key = f"VIP::{sp_id}::{sp_name}" if is_vip else f"UNIT::{sp_id}::{sp_name}::{sp_type}"

    is_amla = (info.get("IS_AMLA", "false").lower() == "true")
    # On AMLA for an existing regular soldier, evolve their veteran persona in-place
    if not is_vip and event == "LEVEL_UP" and is_amla and db_key in personas:
        old_trait = personas[db_key].get("persona", "")
        if old_trait and random.random() < 0.75:
            new_trait = evolve_persona_on_levelup(old_trait, sp_name, sp_type, sp_type, sp_lvl, sp_race, sp_gender, sp_rank, is_amla=True)
            if new_trait != old_trait:
                debug_log(f"AMLA Persona Before [{sp_name} ({sp_type})]: {old_trait}")
                personas[db_key]["persona"] = new_trait
                save_json(PERSONAS_FILE, personas)
                print(f"   [Persona Hardened (AMLA): {sp_name}] {new_trait}")
        return db_key, personas[db_key]["persona"]

    # On LEVEL_UP for a regular soldier, migrate previous class persona to the new class key
    if not is_vip and event == "LEVEL_UP" and db_key not in personas:
        prefix = f"UNIT::{sp_id}::{sp_name}::"
        old_key = next((k for k in list(personas.keys()) if k.startswith(prefix)), None)
        if old_key:
            old_entry = personas.pop(old_key)
            old_type = old_entry.get("type", "Unit")
            old_trait = old_entry.get("persona", "")
            old_entry["type"] = sp_type
            if old_trait and random.random() < 0.85:
                new_trait = evolve_persona_on_levelup(old_trait, sp_name, old_type, sp_type, sp_lvl, sp_race, sp_gender, sp_rank, is_amla=(old_type == sp_type))
                if new_trait != old_trait:
                    debug_log(f"Persona Before [{sp_name} ({old_type})]: {old_trait}")
                    old_entry["persona"] = new_trait
                    print(f"   [Persona Evolved: {sp_name} -> {sp_type}] {new_trait}")
            personas[db_key] = old_entry
            if old_key in unit_recent_lines:
                unit_recent_lines[db_key] = unit_recent_lines.pop(old_key)
            save_json(PERSONAS_FILE, personas)
            return db_key, personas[db_key]["persona"]

    if db_key not in personas:
        if sp_name == "Unnamed" and sp_rank != "LEADER":
            return db_key, ""
        if is_vip:
            if skip_vip_llm:
                return db_key, ""
            print(f"   [VIP Lore] Generating persistent profile for {sp_name} ({sp_rank})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_gender, sp_rank, sp_lvl, scen_id, scen_name, sp_traits)
        elif not config.get("use_archetypes", False):
            if skip_vip_llm or config.get("generation_mode") != "realtime":
                return db_key, ""
            if event in ("DEATH", "NEAR_DEATH"):
                return db_key, ""
            print(f"   [Unit Lore] Generating profile for {sp_name} ({sp_type})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_gender, sp_rank, sp_lvl, scen_id, scen_name, sp_traits)
        else:
            trait = random.choice(ARCHETYPES)
        personas[db_key] = {
            "name": sp_name, "type": sp_type, "race": sp_race,
            "gender": sp_gender, "rank": sp_rank, "persona": trait
        }
        save_json(PERSONAS_FILE, personas)
        print(f"   [Persona: {sp_name} | {sp_rank}] {trait}")
    elif is_vip and (personas[db_key].get("type") != sp_type or (event == "LEVEL_UP" and is_amla)):
        old_type = personas[db_key].get("type", "Unit")
        old_trait = personas[db_key].get("persona", "")
        personas[db_key]["type"] = sp_type
        if old_trait:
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
    sp_type = info.get("SP_TYPE", "Unit")
    sp_rank = info.get("SP_RANK", "REGULAR")
    db_key = f"UNIT::{sp_id}::{sp_name}::{sp_type}"
    unit_recent_lines.pop(db_key, None)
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


def build_vip_pool_key(scen_id: str, event: str, sp_id: str, sp_name: str, situation: str = "") -> str:
    if event == "TURN_SUMMARY" and situation:
        return f"{scen_id}::VIP::TURN_SUMMARY::{situation}::{sp_id}::{sp_name}"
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

        if ev == "TURN_SUMMARY":
            sit = meta.get("situation", "STALEMATE")
            sit_desc_map = {
                "ADVANTAGE": "your forces just dealt heavy blows, slew foes, or hold a clear advantage on the field—issue a confident, commanding remark rallying your troops or mocking the enemy",
                "PRESSURE": "the enemy outnumbers or presses your ranks hard—bark a gritty, resolute order to hold the line and stand firm",
                "LOSSES": "your ranks just took painful losses or heavy wounds this turn—react with grim anger, resolve, or mourning for fallen soldiers without naming specific victims",
                "REINFORCE": "you just mustered fresh reinforcements onto the field—comment on bringing new troops into the fight and preparing the next push",
                "STALEMATE": "the lines are maneuvering and holding position—deliver a sharp tactical observation about the battlefield, weather/time, or the coming clash",
            }
            sit_hint = sit_desc_map.get(sit, sit_desc_map["STALEMATE"])
            task = (
                f"end-of-turn commander battlefield remarks (2 sentences, 18-30 words) as {sp_name} ({u_type}, {race}) surveying the fight: {sit_hint} "
                "(keep it applicable to any turn—never invent specific unit names or exact casualty numbers)"
            )
        elif ev == "LEVEL_UP":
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
                task = "dramatic, memorable final words (2 sentences, 20-32 words) upon taking a fatal blow—or ONLY a 1-2 sentence third-person death throe with animal sounds and NO words if non-sapient beast/monster (even with HERO/LEADER rank)"
            else:
                task = "vivid final dying breaths (8-16 words) matching your biological nature—final words/curse if sapient, or ONLY a 1-sentence third-person death collapse with animal/undead sounds if non-sapient (NO human speech)"
        elif ev == "NEAR_DEATH":
            task = "desperate, breathless survival reactions (2 sentences, 18-30 words) after barely surviving a near-fatal blow on a sliver of HP—or ONLY a 1-2 sentence third-person wounded snarl/recoil with NO words if non-sapient beast/monster (even with HERO/LEADER rank)"
        elif ev == "DEFEND_LEADER":
            loc = f" while holding ground on {terrain}" if terrain else ""
            task = f"commanding, dramatic leader retorts (2-3 sentences, 25-38 words) when struck in battle{loc}—or ONLY a 1-2 sentence third-person ferocious counter-lunge/roar with NO words if non-sapient beast/monster"

        else:
            loc = f" while fighting on {terrain}" if (terrain and terrain != "ANY") else ""
            if sp_rank in ("LEADER", "HERO"):
                task = (
                    f"epic, dramatic commander battle speeches (2-3 sentences, 25-40 words){loc} "
                    "while striking an enemy (refer to the opponent generically as 'foe', 'wretch', or 'enemy'—never assume every target is a mage or the main villain)—or ONLY a 1-2 sentence third-person predatory strike with NO words if non-sapient beast/monster"
                )
            else:
                task = (
                    f"lively, expressive combat lines (1-2 sentences, 12-20 words){loc} "
                    "reflecting your weapon/fighting style and personality (no specific names, never assume the target is a boss)—or ONLY a 1-sentence third-person animal action if non-sapient"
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


    ctx_level = config.get("context_level", "full")
    if ctx_level == "lite":
        sys_p = (
            f"Output ONLY a valid JSON object mapping each Key to an array of {count} short strings in {lang} (no markdown, no quotes inside strings, no asterisks).{style}\n"
            "Rules: Sapient beings speak in first person matching their gender. Non-sapient beasts, insects, or mindless zombies CANNOT speak—write a 1-sentence third-person stage direction of their action/sound."
        )
    elif ctx_level == "balanced":
        sys_p = (
            f"Output ONLY a valid JSON object mapping each Key to an array of {count} distinct strings in {lang} (no markdown, no quotes inside strings, no asterisks).\n"
            f"You voice characters in Battle for Wesnoth.{style}\n"
            "Rules: 1) Sapient beings speak in first person matching grammatical gender. "
            "2) Feral beasts, giant insects/monsters, and mindless zombies (Walking Corpse, Soulless) CANNOT speak—write a 1-sentence stage direction of their movement/sound; sentient undead may utter grim threats. "
            "3) Weave terrain naturally when given."
        )
    else:
        sys_p = (
            f"Output ONLY a valid JSON object mapping each requested Key to an array of {count} distinct strings in {lang}. "
            "No markdown fences, no commentary.\n"
            f"You voice characters in the medieval fantasy tactics game Battle for Wesnoth.{style}\n"
            "RULES:\n"
            "1. Speak strictly in first person, matching each speaker's grammatical gender.\n"
            "2. BIOLOGICAL REALISM OVERRIDES RANK: Civilized beings (including mounted riders like Wolf Riders or Gryphon Riders, where the sapient rider speaks) speak cleanly in first person without animal growls. "
            "Feral beasts, giant insects/arachnids/cephalopods (scorpions, spiders, bats, tentacles, sea monsters), and mindless zombies (Walking Corpse, Soulless) CANNOT speak human words or have human thoughts—EVEN IF their rank is HERO or LEADER! Instead, write ONLY a vivid third-person stage direction describing their physical movement, predatory instinct, or creature sound (e.g., tentacles lashing from the dark water, chitinous mandibles clicking, a wet rattling gasp). "
            "Sentient undead (Skeletons, Ghosts, Ghouls, Liches) MAY utter grim, chilling 5-10 word threats or death rattles in first person.\n"
            "3. Make lines vivid, theatrical, and full of personality—never generic or dry. When a terrain is given, weave it naturally into 1-2 lines without forcing it into every single line.\n"
            f"4. Inflect all terrain and weapon names naturally according to {lang} grammar (no raw uninflected nouns), no quotation marks inside strings, no asterisks, no game stats."
        )

    usr_p = (
        f"Context: Battle for Wesnoth tactical combat. Generate {count} expressive, unique lines per Key in {lang}:\n"
        + "\n".join(specs)
    )

    tokens = max(650, config.get("max_tokens", 500))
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
            vips.append({
                "rank": parts[0], "id": parts[1], "name": parts[2],
                "type": parts[3], "race": parts[4], "gender": parts[5],
                "traits": parts[6] if len(parts) > 6 else ""
            })

    leader_only_types = {v["type"] for v in vips if v["rank"] == "LEADER"} - {
        u[0] for u in units if u[0] not in {v["type"] for v in vips}
    }

    want_reg_atk = (config.get("regular_chance", 45) > 0) or (config.get("hero_chance", 75) > 0)
    want_reg_death = (config.get("regular_death_chance", 65) > 0)
    want_lvl_up = bool(config.get("level_up_reply", True))
    cmd_turn_mode = config.get("commander_turn_mode", "dynamic")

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
                "SP_TRAITS": v.get("traits", ""),
                "SCEN_ID": scen_id, "SCEN_NAME": scen_name
            })
            leader_evs = ["ATTACK", "NEAR_DEATH", "DEATH"]
            if config.get("leader_defend_reply", True):
                leader_evs.append("DEFEND_LEADER")
            if want_lvl_up:
                leader_evs.append("LEVEL_UP")
            for ev in leader_evs:
                pk = build_vip_pool_key(scen_id, ev, v["id"], v["name"])
                tasks.append((pk, {
                    "scen_name": scen_name, "event": ev, "unit_type": v["type"], "race": v["race"],
                    "gender": v["gender"], "persona_desc": v_persona, "terrain": "",
                    "sp_name": v["name"], "sp_rank": "LEADER"
                }))
            if cmd_turn_mode != "off":
                for sit in TURN_SITUATIONS:
                    pk = build_vip_pool_key(scen_id, "TURN_SUMMARY", v["id"], v["name"], situation=sit)
                    tasks.append((pk, {
                        "scen_name": scen_name, "event": "TURN_SUMMARY", "unit_type": v["type"], "race": v["race"],
                        "gender": v["gender"], "persona_desc": v_persona, "terrain": "",
                        "sp_name": v["name"], "sp_rank": "LEADER", "situation": sit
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
            if want_reg_atk:
                tasks.append((build_pool_key(scen_id, "ATTACK", u_type, u_gender, a_tag, "ANY"), {
                    "scen_name": scen_name, "event": "ATTACK", "unit_type": u_type,
                    "race": u_race, "gender": u_gender, "persona_desc": a_desc, "terrain": "ANY"
                }))
            if want_reg_death:
                tasks.append((build_pool_key(scen_id, "DEATH", u_type, u_gender, a_tag), {
                    "scen_name": scen_name, "event": "DEATH", "unit_type": u_type,
                    "race": u_race, "gender": u_gender, "persona_desc": a_desc
                }))
            if want_lvl_up:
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
                "SP_TRAITS": v.get("traits", ""),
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
    if want_reg_atk and detail in ("balanced", "full"):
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
    consecutive_fails = 0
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
        if not lines:
            time.sleep(0.5)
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
            consecutive_fails = 0
            debug_log(f"Cell [{c_idx}/{len(chunks)}] saved +{len(lines)} lines in {time.time() - t0:.1f}s")
        else:
            consecutive_fails += 1
            debug_log(f"Cell [{c_idx}/{len(chunks)}] skipped (bad JSON / empty response, fail {consecutive_fails}/3)")
            if consecutive_fails >= 3:
                llm_ok = False
                print("[Scenario Pool] Paused: LLM failed to return valid JSON 3 times in a row.")
                print("   -> Hint: If your model uses hidden reasoning/thinking, try increasing 'Max tokens' to 1200+ in Settings [4].")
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
    situation = info.get("SITUATION") or info.get("MOOD_TAG") or "STALEMATE"

    _, persona_desc = get_or_create_persona(info, skip_vip_llm=True)

    if event == "TURN_SUMMARY":
        pk = build_vip_pool_key(scen_id, "TURN_SUMMARY", sp_id, sp_name, situation=situation)
    elif sp_rank in ("LEADER", "HERO"):
        pk = build_vip_pool_key(scen_id, event, sp_id, sp_name)
    else:
        a_tag = get_archetype_tag(persona_desc)
        pk = build_pool_key(scen_id, event, sp_type, sp_gender, a_tag, sp_terrain)

    need_save = False
    refill_meta = None

    with matrix_lock:
        pools = matrix_db.get("pools", {})
        bucket = pools.get(pk, [])
        if not bucket and event == "TURN_SUMMARY" and situation != "STALEMATE":
            fb_pk = build_vip_pool_key(scen_id, "TURN_SUMMARY", sp_id, sp_name, situation="STALEMATE")
            if pools.get(fb_pk):
                pk = fb_pk
                bucket = pools[fb_pk]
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
    if event in ("DEATH", "LEVEL_UP", "TURN_SUMMARY"):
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

    wspec_raw = [s.strip().lower() for s in info.get("WSPEC", "").split(",") if s.strip()]
    tg_race_low = info.get("TG_RACE", "").lower()
    unliving = tg_race_low in ("undead", "mechanical", "elemental")

    if event != "DEFEND_LEADER" and wspec_raw:
        if "backstab" in wspec_raw:
            hints.append("ACTIVE BACKSTAB! An ally is distracting the enemy from the front while you strike their unguarded back for double damage—boast about catching them off guard!")
        if "poison" in wspec_raw:
            if unliving:
                hints.append(f"Your [{weapon}] carries venom, but this foe ({tg_race_low}) has no living blood to poison—rely on raw steel instead!")
            else:
                hints.append(f"Your [{weapon}] is coated in deadly poison—taunt the enemy about the venom about to burn through their veins!")
        if "slow" in wspec_raw:
            hints.append(f"Your [{weapon}] entangles or slows the foe—remark on crippling their movement and dragging them down!")
        if "charge" in wspec_raw:
            hints.append(f"All-out CHARGE with [{weapon}]—double damage both ways! Roar about risking everything in a reckless, thunderous collision!")
        if "drain" in wspec_raw and not unliving:
            hints.append(f"Your [{weapon}] drains life force—relish stealing their vitality to mend your own wounds!")
        if "berserk" in wspec_raw:
            hints.append(f"BERSERK frenzy with [{weapon}]—you will fight to the death without stopping until one of you falls!")
        if "marksman" in wspec_raw or "magical" in wspec_raw:
            hints.append(f"Your [{weapon}] strikes with uncanny precision ({', '.join(wspec_raw)})—mock their cover, for they cannot dodge this blow!")
        if "firststrike" in wspec_raw:
            hints.append(f"FIRST STRIKE reach with [{weapon}]—you will skewer them before they even get close enough to swing!")
        if "plague" in wspec_raw and not unliving:
            hints.append(f"PLAGUE CURSE on [{weapon}]—a lethal blow will raise this living foe as a mindless zombie under your command!")


    return f" [TACTICAL CONTEXT: {random.choice(hints)}]" if hints else ""


def should_commander_turn_speak(info: dict) -> tuple[bool, str]:
    cmd_mode = config.get("commander_turn_mode", "dynamic")
    if cmd_mode == "off":
        return False, "commander turn summaries disabled"
    if cmd_mode == "every_turn":
        return True, "every-turn commander commentary"
    if cmd_mode == "every_round":
        is_last = (info.get("IS_LAST_SIDE", "false").lower() == "true")
        if is_last:
            return True, "end-of-round commander council"
        return False, "waiting for end of full round"


    scen_id = info.get("SCEN_ID", "default")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Commander")
    major_flag = info.get("MAJOR") or info.get("NOTABLE") or "false"
    is_major = (major_flag.lower() == "true")
    situation = info.get("SITUATION") or info.get("MOOD_TAG") or "STALEMATE"
    try:
        turn = int(info.get("TURN", "1"))
    except ValueError:
        turn = 1

    key = f"{scen_id}::{sp_id}::{sp_name}"
    last_spoken_turn = commander_turn_cd.get(key, -99)
    turns_passed = turn - last_spoken_turn

    if is_major and turns_passed >= 2:
        commander_turn_cd[key] = turn
        return True, f"major turn event ({situation})"
    if turns_passed >= 2 and turn > 1:
        commander_turn_cd[key] = turn
        return True, f"periodic commander assessment ({situation}, 2+ turns)"

    return False, f"commander cooldown ({turns_passed} turns since last, situation: {situation})"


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
    wrange = info.get("WRANGE", "")
    wtype = info.get("WTYPE", "")
    weapon_desc = weapon
    if wrange or wtype:
        details = ", ".join(x for x in (wrange, wtype) if x)
        weapon_desc = f"{weapon} ({details})"

    tod = info.get("TOD", "day")
    sp_terrain = info.get("SP_TERRAIN", info.get("TERRAIN", "open ground"))
    tg_terrain = info.get("TG_TERRAIN", info.get("TERRAIN", "open ground"))
    turn = info.get("TURN", "1")

    # Skip heavy VIP lore generation when an enemy officer dies on the spot
    skip_vip = (event == "DEATH" and sp_rank in ("HERO", "LEADER"))
    db_key, persona = get_or_create_persona(info, skip_vip_llm=skip_vip)

    ctx_level = config.get("context_level", "full")
    hero_scen_key = f"{scen_id}::{sp_id}"
    wound_note = "" if (event in ("DEATH", "LEVEL_UP", "TURN_SUMMARY") or ctx_level == "lite") else get_wound_note(sp_hp)
    tactical_note = get_tactical_flavor(info, event) if ctx_level in ("full", "deep_rp") else ""

    if event == "TURN_SUMMARY":
        sit = info.get("SITUATION") or info.get("MOOD_TAG") or "STALEMATE"
        my_cnt = info.get("MY_CNT", "?")
        en_cnt = info.get("ENEMY_CNT", "?")
        summary = info.get("SUMMARY", "")
        if not summary:
            parts = []
            if int(info.get("OWN_DEAD", "0") or 0) > 0:
                vip_d = f" ({info.get('OWN_VIP_DEAD')})" if info.get("OWN_VIP_DEAD") else ""
                parts.append(f"lost {info.get('OWN_DEAD')} unit(s){vip_d}")
            if int(info.get("ENEMY_DEAD", "0") or 0) > 0:
                vip_k = f" ({info.get('ENEMY_VIP_DEAD')})" if info.get("ENEMY_VIP_DEAD") else ""
                parts.append(f"slew {info.get('ENEMY_DEAD')} enemy unit(s){vip_k}")
            if info.get("RECRUITS"):
                parts.append(f"recruited: {info.get('RECRUITS')}")
            summary = "; ".join(parts) if parts else "maneuvered and held positions"
        style_rule = (
            f"END OF TURN {turn} ({tod}) COMMANDER ASSESSMENT on [{sp_terrain}]. "
            f"Situation: {sit} (Your forces: {my_cnt} units vs visible enemies: {en_cnt}). "
            f"What happened this turn: {summary}. "
            "Deliver a vivid 2-sentence in-character commander remark (18-32 words) reacting to this turn's events, casualties, recruits, or time of day, addressing your troops or taunting the enemy (NEVER cite raw game numbers, HP, or unit counts!)."
        )
        tokens_limit = 185
    elif event == "LEVEL_UP":
        is_amla = (info.get("IS_AMLA", "false").lower() == "true")
        gear_hint = f" (Your weapons: [{weapon}].)" if weapon and weapon != "promotion" else ""
        if is_amla:
            if sp_rank in ("LEADER", "HERO"):
                style_rule = (
                    f"Already a seasoned {sp_type}, you catch a second wind in the heat of battle—wounds closing and resolve surging!{gear_hint} "
                    "Deliver a vivid 2-sentence reaction in first person about shaking off fatigue and fighting on (do NOT claim you were promoted to a new rank; or a 1-sentence feral roar if non-sapient)."
                )
                tokens_limit = 180
            else:
                style_rule = (
                    f"Already a seasoned {sp_type}, you catch a second wind in the thick of combat—shaking off wounds with renewed grit!{gear_hint} "
                    "Utter a vivid 1-sentence battle cry in first person about fighting on with fresh strength (do NOT claim a new rank/title; or a 1-sentence feral roar if non-sapient)."
                )
                tokens_limit = 95
        elif sp_rank in ("LEADER", "HERO"):
            style_rule = (
                f"You have just proven yourself in combat and advanced to {sp_type}!{gear_hint} "
                "Deliver a vivid 2-sentence reaction in first person fitting your class, race, and character (whether sharper martial grit, deeper arcane mastery, or monstrous growth—never RPG stats or LitRPG power-up clichés). "
                "(Or a 1-sentence feral roar if non-sapient.)"
            )
            tokens_limit = 190
        else:
            style_rule = (
                f"You have just proven yourself in combat and advanced to {sp_type}!{gear_hint} "
                "Utter a vivid 1-sentence battle cry in first person fitting your class, race, and character (whether sharper grit, arcane mastery, or monstrous growth—never RPG stats or LitRPG power-up clichés). "
                "(Or a 1-sentence feral roar if non-sapient.)"
            )
            tokens_limit = 95
    elif event == "DEATH":
        plague_note = ""
        if info.get("PLAGUE_RAISE") == "true":
            plague_note = " HORROR OF PLAGUE: Their necromantic curse is already twisting your dying body—you feel yourself rising as a mindless zombie to turn against your own comrades!"
        if sp_rank in ("LEADER", "HERO"):
            style_rule = f"FATAL BLOW from your killer {tg_name} ({tg_type}, [{weapon_desc}])!{plague_note} Situation: Mortal blow taken; collapsing and unable to fight back. If sapient, speak bitter, shocked, or defiant dying words (2 sentences, 20-32 words) without repeating your attack lines; if non-sapient beast/monster/zombie (even if HERO/LEADER), write ONLY a 1-2 sentence third-person death throe with animal sounds and NO words or thoughts."
            tokens_limit = 180
        else:
            style_rule = f"FATAL BLOW from your killer {tg_name} ({tg_type}, [{weapon_desc}])!{plague_note} Situation: Mortal blow taken; collapsing and unable to fight back. If sapient, speak bitter, shocked, or defiant dying words (7-14 words) as you fall; if non-sapient beast/monster/zombie, write ONLY a 1-sentence third-person death collapse with NO words."
            tokens_limit = 110

    elif event == "NEAR_DEATH":
        if sp_rank in ("LEADER", "HERO"):
            style_rule = f"BARELY SURVIVED a near-fatal clash with {tg_name} ({tg_type}, [{weapon_desc}]) at {sp_hp} HP! If sapient, gasping through blood and shock, deliver a gritty 2-sentence reaction (20-32 words) about cheating death; if non-sapient beast/monster/zombie (even if HERO/LEADER), write ONLY a 1-2 sentence third-person wounded snarl/recoil with NO words or thoughts."
            tokens_limit = 175
        else:
            style_rule = f"BARELY SURVIVED a near-fatal clash with {tg_name} ({tg_type}, [{weapon_desc}]) at {sp_hp} HP! If sapient, gasping in shock and pain, utter a raw 1-sentence reaction (10-18 words) about surviving by a miracle; if non-sapient beast/monster/zombie, write ONLY a 1-sentence third-person pained hiss/snarl with NO words."
            tokens_limit = 110
    elif event == "DEFEND_LEADER":
        angle_hint = random.choice(DEFEND_LEADER_ANGLES) if config.get("use_archetypes", False) else "React unpredictably from your unique personality to the attacker and their weapon."
        style_rule = f"DEFENDING LEADER on [{sp_terrain}] against {tg_name} ({tg_type}, [{weapon_desc}]). If sapient, {angle_hint} Write 2-3 sentences (25-36 words) without claiming you attacked first; if non-sapient beast/monster, write ONLY a 1-2 sentence third-person ferocious counter-lunge/roar with NO words."
        tokens_limit = 185
    else:
        if tg_rank == "LEADER":
            strike_hint = random.choice(BOSS_STRIKE_ANGLES) if config.get("use_archetypes", False) else "Deliver a bold 2-3 sentence challenge (25-40 words) aimed at the enemy leader."
            style_rule = f"ATTACKER on [{sp_terrain}] striking enemy leader {tg_name} with [{weapon_desc}]. If sapient, {strike_hint}; if non-sapient beast/monster (even if HERO/LEADER), write ONLY a 1-2 sentence third-person vicious predatory strike with NO words."
            tokens_limit = 200
        elif sp_rank == "LEADER":
            style_rule = f"ATTACKING LEADER on [{sp_terrain}] striking {tg_type} with [{weapon_desc}]. Deliver a commanding 2-sentence remark (18-28 words) (or a 1-sentence brutal strike if non-sapient)."
            tokens_limit = 150
        elif sp_rank == "HERO":
            is_epic = (not config["hero_epic_once"] or hero_scen_key not in hero_spoken_epic)
            if is_epic:
                hero_spoken_epic.add(hero_scen_key)
                style_rule = f"ATTACKER (HERO) on [{sp_terrain}] charging {tg_name} ({tg_type}) with [{weapon_desc}]. Deliver a dramatic 2-3 sentence speech (25-38 words) (or a 1-2 sentence strike description if non-sapient)."
                tokens_limit = 190
            else:
                style_rule = f"ATTACKER (VETERAN) on [{sp_terrain}] striking {tg_name} ({tg_type}) with [{weapon_desc}]. Deliver a punchy tactical remark (12-18 words) (or a 1-sentence lunge if non-sapient)."
                tokens_limit = 105
        else:
            style_rule = f"ATTACKER on [{sp_terrain}] striking {tg_name} ({tg_type}) with [{weapon_desc}]. Deliver ONE lively, expressive battle cry (10-16 words) fitting your weapon and personality (or a 1-sentence creature action if non-sapient)."
            tokens_limit = 90

    lang = config.get("language", "English")
    custom_style = f" Style: {config['custom_style_prompt']}." if config.get("custom_style_prompt") else ""
    tokens_limit = max(tokens_limit, config.get("max_tokens", 500))

    clash_context = ""
    if event == "DEFEND_LEADER":
        prev_blow = last_strike_line.pop(f"{tg_name}->{sp_name}", "")
        if prev_blow:
            clash_context = f"\n{tg_name} just shouted while striking you: \"{prev_blow}\" (Respond directly to their words or attack, NEVER copy them!)"

    if ctx_level == "lite":
        timing_short = " Strike is BEFORE impact—never narrate hit/damage." if event == "ATTACK" else ""
        system_prompt = (
            f"Output ONLY the raw in-character line or stage direction in {lang} (no reasoning, intros, [Note:] blocks, dice rolls, HP numbers, or asterisks; put spoken words in '...'). "
            f"Non-sapient beasts/monsters/zombies: 1-sentence third-person action of SPEAKER only. "
            f"Sapient: first-person speech as SPEAKER ({sp_gender.upper()}) vs {tg_gender.upper()}.{timing_short}{custom_style}"
        )
        p_short = f" | Persona: {persona}" if persona else ""
        target_short = "" if event == "LEVEL_UP" else f" -> Target: {tg_name} ({tg_type}, {tg_gender.upper()})"
        user_prompt = (
            f"Event: {event} | SPEAKER: {sp_name} ({sp_rank}, {sp_type}, {sp_race}, {sp_gender.upper()}, tile: {sp_terrain}, weapon: [{weapon_desc}]){p_short}{target_short}{clash_context}\n"
            f"Task: {style_rule}\nLine in {lang}:"
        )
    elif ctx_level == "balanced":
        timing_bal = " Strike is BEFORE impact—describe only the wind-up or battle cry, NEVER landing a hit or damage." if event == "ATTACK" else ""
        system_prompt = (
            f"Output ONLY the raw in-character line or stage direction in {lang} (no reasoning, intros, [Note:] blocks, dice rolls, HP numbers, or asterisks; put spoken words in '...' if mixed with narration).\n"
            f"1. Sapient beings speak strictly in first person as SPEAKER ({sp_gender.upper()}) addressing {tg_gender.upper()}, never narrating target's actions.\n"
            "2. Non-sapient beasts, monsters, or mindless zombies: 1-sentence third-person stage direction of SPEAKER only.\n"
            f"3. {style_rule}{timing_bal}\n"
            f"4. Use natural {lang} grammar, keep terrains distinct, and shift focus to the current target rather than repeating your last line.{custom_style}"
        )
        if event == "LEVEL_UP":
            opponent_block = "OPPONENT: None (advancement)"
        elif event == "DEATH":
            opponent_block = f"KILLER: {tg_name} ({tg_rank}, {tg_type}, {tg_race}, {tg_gender.upper()}, tile: {tg_terrain}) with [{weapon_desc}]"
        elif event == "DEFEND_LEADER":
            opponent_block = f"ATTACKER: {tg_name} ({tg_rank}, {tg_type}, {tg_race}, {tg_gender.upper()}, tile: {tg_terrain}) with [{weapon_desc}]"
        else:
            opponent_block = f"TARGET: {tg_name} ({tg_rank}, {tg_type}, {tg_race}, {tg_gender.upper()}, tile: {tg_terrain}) | Weapon: [{weapon_desc}]"

        my_prev = unit_recent_lines.get(db_key, []) if db_key else []
        self_history_block = (
            "\n[LAST LINE SPOKEN — keep continuity & character voice, but use a DIFFERENT opening and fresh wording; NEVER copy sentences from it]: "
            + " | ".join(my_prev)
        ) if my_prev else ""

        user_prompt = (
            f"Battle: '{scen_name}', turn {turn}, {tod} | {event}\n"
            f"SPEAKER: {sp_name} ({sp_rank}, lvl {sp_lvl}, {sp_type}, {sp_race}, {sp_gender.upper()}, tile: {sp_terrain}, HP: {sp_hp}){wound_note}\n"
            f"{f'PERSONALITY: {persona}' + chr(10) if persona else ''}"
            f"{opponent_block}"
            f"{clash_context}"
            f"{self_history_block}\n"
            f"Line in {lang}:"
        )
    else:
        timing_rule = " The strike is ONLY beginning—dice have NOT been rolled yet. Describe ONLY the wind-up, charge, aim, or battle cry BEFORE impact; NEVER describe landing a hit, dealing damage, wounding, or the target's reaction." if event == "ATTACK" else ""
        rp_depth_rule = (
            "5. DEEP-RP FOCUS: Let SPEAKER's personal backstory, past life, and deeper reason for fighting ('why they are here') subtly color their thoughts, doubts, vows, or dying words—not just the immediate sword swing."
            if ctx_level == "deep_rp" else ""
        )
        system_prompt = (
            f"Output ONLY the raw in-character line or stage direction in {lang}. "
            f"NEVER write intros, rule explanations, [Note: ...] blocks, dice-roll announcements, asterisks, modern anachronisms, or game stats/HP numbers.\n"
            f"Rules for Battle for Wesnoth tactical combat:\n"
            f"1. Sapient beings and sentient undead speak strictly in first person as 'SPEAKER' (without addressing yourself by your own name), matching YOUR gender ({sp_gender.upper()}) and addressing the opponent's gender ({tg_gender.upper()}). If you include any action narration alongside spoken dialogue, enclose the spoken words in single quotes ('...') so speech stands out clearly.\n"
            "2. BIOLOGICAL REALISM OVERRIDES RANK: Check ONLY SPEAKER's species/nature (note: mounted riders like Wolf Riders or Gryphon Riders have SAPIENT riders who speak normally). If SPEAKER is a non-sapient beast, monster, giant insect, or mindless undead—EVEN IF their rank is HERO or LEADER—NEVER give them spoken words, quotes, or human thoughts; write ONLY a third-person stage direction of their physical action and animal sounds. Otherwise, speak strictly in first person as SPEAKER (never narrate the target's actions).\n"
            f"3. {style_rule}{timing_rule}\n"
            f"4. Use natural {lang} grammar, never mix up your terrain with the enemy's terrain, and avoid repeating your own previous lines.{custom_style}\n"
            f"{rp_depth_rule}"
        )
        if event == "LEVEL_UP":
            opponent_block = "OPPONENT: None (self advancement)"
        elif event == "DEATH":
            opponent_block = (
                f"KILLER: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, STRICT GENDER: {tg_gender.upper()}, "
                f"standing on: {tg_terrain}, HP: {tg_hp}) who just slew SPEAKER with [{weapon_desc}]"
            )
        elif event == "DEFEND_LEADER":
            opponent_block = (
                f"INCOMING ATTACKER: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, STRICT GENDER: {tg_gender.upper()}, "
                f"standing on: {tg_terrain}, HP: {tg_hp}) striking SPEAKER with [{weapon_desc}]"
            )
        else:
            opponent_block = (
                f"TARGET ENEMY: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, STRICT GENDER: {tg_gender.upper()}, "
                f"standing on: {tg_terrain}, HP: {tg_hp}) | SPEAKER's weapon: [{weapon_desc}]"
            )

        my_prev = unit_recent_lines.get(db_key, []) if db_key else []
        self_history_block = (
            "\n[LAST LINE SPOKEN — keep continuity & character voice, but use a DIFFERENT opening and fresh wording; NEVER copy sentences from it]: "
            + " | ".join(my_prev)
        ) if my_prev else ""

        user_prompt = (
            f"Scenario: '{scen_name}', turn {turn}, {tod} | Event: {event}\n"
            f"SPEAKER: {sp_name} ({sp_rank}, lvl {sp_lvl}, {sp_type}, {sp_race}, STRICT GENDER: {sp_gender.upper()}, "
            f"your tile terrain: {sp_terrain}, HP: {sp_hp}){wound_note}{tactical_note}\n"
            f"{f'YOUR PERSONALITY: {persona}' + chr(10) if persona else ''}"
            f"{opponent_block}"
            f"{clash_context}"
            f"{self_history_block}\n"
            f"Line in {lang}:"
        )

    reply = clean_line(call_llm_raw(system_prompt, user_prompt, max_tokens=tokens_limit, temp=0.90))
    if reply and db_key and reply in unit_recent_lines.get(db_key, []):
        return ""
    if reply:
        if db_key and event != "DEATH":
            unit_recent_lines.setdefault(db_key, deque(maxlen=1)).append(reply)
        if event == "ATTACK":
            last_strike_line[f"{sp_name}->{tg_name}"] = reply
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
                        unit_recent_lines.clear()
                        last_strike_line.clear()
                        hero_spoken_epic.clear()
                        leader_state.clear()
                        commander_turn_cd.clear()
                        recent_vip_deaths.clear()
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
                        sp_type = info.get("SP_TYPE", "Unit")
                        db_key = f"VIP::{sp_id}::{sp_name}" if sp_rank in ("LEADER", "HERO") else f"UNIT::{sp_id}::{sp_name}::{sp_type}"
                        if db_key in personas and personas[db_key].get("persona"):
                            desc = personas[db_key]["persona"]
                        elif not config.get("use_archetypes", False) and config.get("generation_mode") == "realtime":
                            _, desc = get_or_create_persona(info)
                        else:
                            desc = "No persona assigned yet (unit has not spoken in combat)."
                        write_wml_reply(req_id, desc)
                        continue

                    if event == "TURN_SUMMARY":
                        sp_name = info.get("SP_NAME", "Commander")
                        side_num = info.get("SIDE", "?")
                        sit = info.get("SITUATION") or info.get("MOOD_TAG") or "STALEMATE"
                        print(f"\n[TURN_SUMMARY ID:{req_id}] Side {side_num} Commander {sp_name} ({sit})")
                        ai_reply = ""
                        allow, reason = should_commander_turn_speak(info)
                        if not allow:
                            stats["skipped"] += 1
                            print(f"-> [Skipped: {reason}] (Spoken: {stats['spoken']}, Skipped: {stats['skipped']})")
                        else:
                            print(f"-> [Commander Trigger: {reason}]")
                            council_raw = info.get("COUNCIL", "")
                            members = []
                            for chunk in council_raw.split(";"):
                                parts = chunk.strip().split("~")
                                if len(parts) >= 6 and parts[0]:
                                    members.append({
                                        "id": parts[0], "name": parts[1], "type": parts[2],
                                        "race": parts[3], "gender": parts[4], "rel": parts[5],
                                        "lvl": parts[6] if len(parts) > 6 else "2",
                                        "terrain": parts[7] if len(parts) > 7 else "flat",
                                        "traits": parts[8] if len(parts) > 8 else "",
                                        "side": parts[9] if len(parts) > 9 else side_num,
                                        "status": parts[10] if len(parts) > 10 else "EVEN",
                                        "balance": parts[11] if len(parts) > 11 else "",
                                        "team": parts[12] if len(parts) > 12 and parts[12] else ("TEAM_A" if parts[5] in ("ACTIVE", "ALLY") else f"SIDE_{parts[9] if len(parts) > 9 else ''}"),
                                        "align": parts[13] if len(parts) > 13 and parts[13] else "neutral",
                                    })



                            is_round_end = (config.get("commander_turn_mode") == "every_round")
                            try:
                                turn_int = int(info.get("TURN", "1"))
                            except ValueError:
                                turn_int = 1

                            # Rotate who opens the council each round so the same commander doesn't always speak first
                            if is_round_end and len(members) >= 2:
                                shift = (turn_int - 1) % len(members)
                                members = members[shift:] + members[:shift]

                            if mode == "realtime" and len(members) >= 2:
                                live_busy.set()
                                try:
                                    scen_id = info.get("SCEN_ID", "unknown")
                                    scen_name = info.get("SCEN_NAME", "Battle")
                                    tod = info.get("TOD", "day")
                                    summary = (info.get("ROUND_SUMMARY") if is_round_end else info.get("SUMMARY")) or info.get("SUMMARY", "maneuvered and held positions")
                                    lang = config.get("language", "English")
                                    custom_style = f" Style: {config['custom_style_prompt']}." if config.get("custom_style_prompt") else ""

                                    # Track fallen VIPs/Leaders for 2 rounds so commanders react to major deaths
                                    recent_vip_deaths[:] = [d for d in recent_vip_deaths if (turn_int - d["turn"]) <= 1]
                                    if is_round_end and info.get("ROUND_SUMMARY"):
                                        for seg in info["ROUND_SUMMARY"].split("|"):
                                            if "slew:" in seg or "fell:" in seg:
                                                for m_vip in re.finditer(r"([A-Za-zА-Яа-яЁё0-9_' -]+\[(?:LEADER|HERO) [^\]]+\])", seg):
                                                    v_tag = m_vip.group(1).strip()
                                                    if not any(d["label"] == v_tag for d in recent_vip_deaths):
                                                        recent_vip_deaths.append({"turn": turn_int, "label": v_tag})

                                    # Compute illumination & alignment tactical note
                                    try:
                                        l_bonus = int(info.get("LAWFUL_BONUS", "0"))
                                    except ValueError:
                                        l_bonus = 0
                                    is_static_tod = (info.get("STATIC_TOD", "false").lower() == "true")
                                    team_aligns = {}
                                    for m in members:
                                        tm = m.get("team", m["rel"])
                                        team_aligns.setdefault(tm, set()).add(m.get("align", "neutral"))
                                    all_aligns = set().union(*team_aligns.values()) if team_aligns else {"neutral"}

                                    if is_static_tod:
                                        if l_bonus < 0 and "chaotic" in all_aligns and len(all_aligns) > 1:
                                            tod_note = f"Environment: {tod} (perpetual underground darkness, no day/night cycle — favors chaotic forces; NEVER mention sunrise or nightfall!)"
                                        elif l_bonus > 0 and "lawful" in all_aligns and len(all_aligns) > 1:
                                            tod_note = f"Environment: {tod} (perpetual radiant lighting, no day/night cycle — favors lawful forces; NEVER mention nightfall!)"
                                        else:
                                            tod_note = f"Environment: {tod} (static indoor/cavern lighting, no day/night cycle — gives neither side a lighting advantage; NEVER mention dawn or nightfall!)"
                                    else:
                                        if l_bonus > 0:
                                            if "lawful" in all_aligns and ("chaotic" in all_aligns or "neutral" in all_aligns) and len(all_aligns) > 1:
                                                fav_names = [m["name"] for m in members if m.get("align") == "lawful"]
                                                tod_note = f"Time: {tod} (bright daylight — favors lawful forces of {', '.join(fav_names)} and weakens chaotic enemies)"
                                            else:
                                                tod_note = f"Time: {tod} (daylight — neither side holds an alignment lighting advantage over the other)"
                                        elif l_bonus < 0:
                                            if "chaotic" in all_aligns and ("lawful" in all_aligns or "neutral" in all_aligns) and len(all_aligns) > 1:
                                                fav_names = [m["name"] for m in members if m.get("align") == "chaotic"]
                                                tod_note = f"Time: {tod} (night darkness — favors chaotic forces of {', '.join(fav_names)} and hampers lawful enemies)"
                                            else:
                                                tod_note = f"Time: {tod} (night darkness — both sides fight on equal footing in the dark, neither holds a night advantage)"
                                        else:
                                            if "liminal" in all_aligns and len(all_aligns) > 1:
                                                fav_names = [m["name"] for m in members if m.get("align") == "liminal"]
                                                tod_note = f"Time: {tod} (twilight — favors liminal forces of {', '.join(fav_names)})"
                                            else:
                                                tod_note = f"Time: {tod} (twilight transition — neutral lighting, neither side holds a bonus right now)"

                                    # Map per-commander round events with priority tags ([CRITICAL], [MAJOR], [MINOR])
                                    per_leader_events = {}
                                    has_major_clash = bool(recent_vip_deaths)
                                    if is_round_end and info.get("ROUND_SUMMARY"):
                                        for seg in info["ROUND_SUMMARY"].split("|"):
                                            if ":" in seg:
                                                k_name, v_ev = seg.split(":", 1)
                                                v_clean = v_ev.strip()
                                                if any(w in v_clean for w in ("COMMANDER", "LEADER", "HERO", "lost ", "killed ", "promoted:")):
                                                    has_major_clash = True
                                                per_leader_events[k_name.strip()] = v_clean

                                    vip_mem_banner = ""
                                    if recent_vip_deaths:
                                        fallen_str = ", ".join(d["label"] for d in recent_vip_deaths)
                                        vip_mem_banner = f" | [CRITICAL — RECENT FALLEN COMMANDERS/HEROES: {fallen_str}]"

                                    c_ctx = config.get("context_level", "full")
                                    if is_round_end and has_major_clash and per_leader_events:
                                        cleaned_segs = []
                                        for m_chk in members:
                                            ev_chk = per_leader_events.get(m_chk["name"], "")
                                            if ev_chk:
                                                if "recruited " in ev_chk:
                                                    b_r, r_p = ev_chk.split("recruited ", 1)
                                                    r_its = [x.strip() for x in r_p.split(",") if x.strip()]
                                                    t_r = sum(int(x.split("x ", 1)[0]) if "x " in x and x.split("x ", 1)[0].isdigit() else 1 for x in r_its)
                                                    if t_r < 3:
                                                        ev_chk = b_r.rstrip(", ")
                                                if ev_chk:
                                                    cleaned_segs.append(f"{m_chk['name']}: {ev_chk}")
                                        if cleaned_segs:
                                            summary = " | ".join(cleaned_segs)

                                    roster_specs = []
                                    for idx_m, m in enumerate(members, 1):
                                        m_db_key, m_persona = get_or_create_persona({
                                            "SP_ID": m["id"], "SP_NAME": m["name"], "SP_TYPE": m["type"],
                                            "SP_RACE": m["race"], "SP_GENDER": m["gender"], "SP_RANK": "LEADER",
                                            "SP_LVL": m["lvl"], "SP_TRAITS": m["traits"],
                                            "SCEN_ID": scen_id, "SCEN_NAME": scen_name
                                        }, skip_vip_llm=(c_ctx == "lite"))
                                        raw_ev = per_leader_events.get(m["name"], "maneuvered and held positions")
                                        if has_major_clash and "recruited " in raw_ev:
                                            before_rec, rec_part = raw_ev.split("recruited ", 1)
                                            rec_items = [x.strip() for x in rec_part.split(",") if x.strip()]
                                            total_rec = sum(int(x.split("x ", 1)[0]) if "x " in x and x.split("x ", 1)[0].isdigit() else 1 for x in rec_items)
                                            if total_rec < 3:
                                                raw_ev = before_rec.rstrip(", ") if before_rec.strip(", ") else "maneuvered and held positions"
                                        my_ev = raw_ev
                                        raw_st = m.get("status", "EVEN")
                                        is_crippled = "+CRIPPLED" in raw_st
                                        st_code = raw_st.replace("+CRIPPLED", "")

                                        my_team = m.get("team", m["rel"])
                                        allies_names = [x["name"] for x in members if x["id"] != m["id"] and x.get("team", x["rel"]) == my_team]
                                        enemies_names = [x["name"] for x in members if x["id"] != m["id"] and x.get("team", x["rel"]) != my_team]
                                        bracket_tag = f"[ALLY OF: {', '.join(allies_names)} | ENEMY OF: {', '.join(enemies_names)}]" if allies_names else f"[SOLO / ENEMY OF: {', '.join(enemies_names)}]"

                                        if c_ctx == "lite":
                                            st_short = f"{st_code}{'+PERSONAL_CRIPPLED' if is_crippled else ''}"
                                            ev_short = my_ev if is_round_end else (summary if idx_m == 1 else "reacting")
                                            roster_specs.append(
                                                f'{idx_m}. Key "{m["id"]}": {m["name"]} {bracket_tag} ({m["type"]}, {m["gender"].upper()}) | Status: {st_short} | Events: {ev_short}'
                                            )
                                        elif c_ctx == "balanced":
                                            st_bal = f"{st_code}{' [PERSONAL FORCES CRIPPLED]' if is_crippled else ''}"
                                            bal_txt = f" ({m['balance']})" if m.get("balance") else ""
                                            p_short = f" | Persona: {m_persona}" if m_persona else ""
                                            prev_c = unit_recent_lines.get(f"COUNCIL::{m['id']}", [])
                                            avoid_c = f" | Avoid repeating: \"{prev_c[-1]}\"" if prev_c else ""
                                            ev_bal = my_ev if is_round_end else (summary if idx_m == 1 else f"answer {members[idx_m - 2]['name']}")
                                            roster_specs.append(
                                                f'{idx_m}. Key "{m["id"]}": {m["name"]} {bracket_tag} ({m["type"]}, {m["race"]}, {m["gender"].upper()}){p_short} | Pos: {st_bal}{bal_txt} | Own events: [{ev_bal}]{avoid_c}'
                                            )
                                        else:
                                            st_map = {
                                                "LAST_STAND": "CRITICAL / CORNERED (your alliance is nearly wiped out and heavily outmatched—speak with desperation, grim defiance, panic, or bitter realism; NO cheap boasts about easy victory or a single recruit saving you!)",
                                                "OUTNUMBERED": "OUTNUMBERED / UNDER PRESSURE (enemy forces clearly outmatch your alliance in troop levels—show tension, urgency, or grim determination to hold the line)",
                                                "DOMINATING": "DOMINATING / WINNING (your alliance holds a clear advantage in troop levels—press the attack with confidence or demand surrender)",
                                                "EVEN": "CONTESTED BATTLE (forces are roughly matched)",
                                            }
                                            crippled_note = " + [PERSONAL FORCES CRIPPLED: your own personal warband is nearly wiped out (<15% of alliance strength); acknowledge your heavy personal losses or lean on your allies!]" if is_crippled else ""
                                            bal_txt = f" ({m['balance']})" if m.get("balance") else ""
                                            st_note = f" | BATTLEFIELD POSITION: {st_map.get(st_code, st_map['EVEN'])}{crippled_note}{bal_txt}"
                                            ev_note = f"{st_note} | STRICTLY YOUR SIDE'S EVENTS ONLY: [{my_ev}]"

                                            prev_c = unit_recent_lines.get(f"COUNCIL::{m['id']}", [])
                                            avoid_c = f" | Do NOT repeat your previous line: \"{prev_c[-1]}\"" if prev_c else ""

                                            diplomacy_str = f" | YOUR ALLIES: {', '.join(allies_names) if allies_names else 'none'} | YOUR ENEMIES: {', '.join(enemies_names) if enemies_names else 'none'}"

                                            if idx_m == 1:
                                                if is_round_end:
                                                    role_hint = f"1st speaker opening the end-of-round exchange{diplomacy_str}{ev_note}. React specifically to YOUR OWN actions or the major clashes of this round."
                                                else:
                                                    role_hint = f"1st speaker (just finished their turn, status: {sit}, actions: {summary}){diplomacy_str}. Open the exchange by reacting to your turn's events."
                                            else:
                                                prev_m = members[idx_m - 2]
                                                prev_is_ally = (prev_m.get("team", prev_m["rel"]) == my_team)
                                                prev_tone = (
                                                    f"{prev_m['name']} is YOUR ALLY—back them up, coordinate, or offer dry comradeship (NEVER threaten to shoot or kill your ally!)"
                                                    if prev_is_ally else
                                                    f"{prev_m['name']} is YOUR ENEMY—taunt, defy, or answer their challenge!"
                                                )
                                                role_hint = (
                                                    f"Speaker #{idx_m}{diplomacy_str}{ev_note}. "
                                                    f"You heard {members[0]['name']}'s opening words AND {prev_m['name']}'s reply right before you ({prev_tone}). Respond directly to what was just said!"
                                                )

                                            p_str = f" | Personality: {m_persona}" if m_persona else ""
                                            roster_specs.append(
                                                f'{idx_m}. Key "{m["id"]}": {m["name"]} {bracket_tag} ({m["type"]}, {m["race"]}, {m["gender"].upper()}, tile: {m["terrain"]}){p_str}. Role: {role_hint}{avoid_c}'
                                            )

                                    report_label = "Full-round battle report by commander (strictly respect who did what!)" if is_round_end else "Active side events"
                                    if c_ctx == "lite":
                                        sys_p = (
                                            f"Output ONLY a valid JSON object mapping each Key to a 1-2 sentence in-character line (12-22 words) in {lang} (no markdown, no quotes inside strings, no asterisks, no stats).{custom_style}\n"
                                            "Rules: Speak in first person matching gender as a sequential relay (#1 opens, #2 answers #1, etc.). Never threaten [ALLY OF]; never claim kills not in your own Events."
                                        )
                                        usr_p = (
                                            f"Battle: '{scen_name}', turn {turn_int}, {tod}{vip_mem_banner} | Report: {summary}\n"
                                            "Commanders in speaking order:\n" + "\n".join(roster_specs)
                                        )
                                    elif c_ctx == "balanced":
                                        sys_p = (
                                            f"Output ONLY a valid JSON object mapping each Key to a 1-2 sentence in-character line (14-24 words) in {lang} (no markdown, no quotes inside strings, no asterisks, no stats).{custom_style}\n"
                                            "1. First person matching gender; sequential relay conversation (#1 opens, #2 replies to #1, etc.).\n"
                                            "2. Never threaten [ALLY OF]; only claim kills listed in your own events; prioritize VIP deaths/promotions over routine recruits."
                                        )
                                        usr_p = (
                                            f"Scenario: '{scen_name}', turn {turn_int}, {tod}{vip_mem_banner} | Report: {summary}\n"
                                            "Visible commanders in order:\n" + "\n".join(roster_specs)
                                        )
                                    else:
                                        sys_p = (
                                            f"Output ONLY a valid JSON object mapping each commander's Key to a 1-2 sentence in-character dialogue string (15-26 words) in {lang}. "
                                            "No markdown fences, no commentary, no quotation marks inside strings, no asterisks, no game stats/HP numbers.\n"
                                            f"You are writing a sequential battlefield exchange between visible commanders in Battle for Wesnoth.{custom_style}\n"
                                            "RULES:\n"
                                            "1. Speak strictly in first person matching each commander's grammatical gender.\n"
                                            "2. Make it a connected relay conversation in order: #1 sets the topic from the battle report; #2 answers #1; #3 answers #1 and #2, etc.\n"
                                            "3. ALLIANCE & OWNERSHIP: Respect each speaker's [ALLY OF] vs [ENEMY OF] tag—NEVER threaten or mock your own ally! Strictly stick to YOUR OWN side's events—NEVER claim kills or enemy casualties if your own events list none, and ONLY the commander whose events list a kill may claim it.\n"
                                            "4. EVENT PRIORITY: If a Leader/Hero recently fell, or units died/promoted this round, react to those dramatic turning points—do NOT boast about routine low-level recruits when real blood was spilled.\n"
                                            "5. Keep every line fresh—vary openings and metaphors, and never repeat cliches like 'shadows grow long' or 'your arrogance' across turns."
                                        )
                                        usr_p = (
                                            f"Scenario: '{scen_name}', turn {turn_int} | {tod_note}{vip_mem_banner} | {report_label}: {summary}\n"
                                            "Visible commanders in speaking order:\n" + "\n".join(roster_specs)
                                        )

                                    c_tokens = max(650, config.get("max_tokens", 500), len(members) * 140)
                                    raw_c = call_llm_raw(sys_p, usr_p, max_tokens=c_tokens, temp=0.92)
                                    raw_clean = re.sub(r"^```(?:json)?|```$", "", raw_c.strip(), flags=re.MULTILINE).strip()
                                    chain = []
                                    try:
                                        obj = json.loads(raw_clean)
                                        if isinstance(obj, dict):
                                            for m in members:
                                                raw_val = obj.get(m["id"]) or obj.get(m["name"]) or ""
                                                if isinstance(raw_val, dict):
                                                    raw_val = next((v for v in raw_val.values() if isinstance(v, str)), "")
                                                ln = clean_line(str(raw_val))
                                                if ln:
                                                    unit_recent_lines.setdefault(f"COUNCIL::{m['id']}", deque(maxlen=1)).append(ln)
                                                    chain.append(f"{m['id']}::{ln}")
                                    except Exception:
                                        pass
                                    ai_reply = "||".join(chain) if chain else build_realtime_reply(info)
                                finally:
                                    live_busy.clear()
                            elif mode == "realtime":
                                ai_reply = build_realtime_reply(info)
                            else:
                                # Smart Pool: full council on Every Round; 2-commander banter on Dynamic / Every Turn
                                if is_round_end and members:
                                    target_list = members
                                elif len(members) >= 2:
                                    others = [m for m in members[1:]]
                                    target_list = [members[0], random.choice(others)]
                                else:
                                    target_list = members or [{"id": info.get("SP_ID", "unknown"), "name": sp_name, "type": info.get("SP_TYPE", "Unit"), "gender": info.get("SP_GENDER", "male"), "rel": "ACTIVE"}]
                                chain = []
                                used_in_turn = set()
                                for idx_m, m in enumerate(target_list):
                                    m_sit = sit if idx_m == 0 else ("PRESSURE" if (m["rel"] == "ENEMY" and sit == "ADVANTAGE") else ("ADVANTAGE" if (m["rel"] == "ENEMY" and sit == "LOSSES") else "STALEMATE"))
                                    m_info = dict(info)
                                    m_info["SP_ID"] = m["id"]
                                    m_info["SP_NAME"] = m["name"]
                                    m_info["SP_TYPE"] = m["type"]
                                    m_info["SP_GENDER"] = m["gender"]
                                    m_info["SITUATION"] = m_sit
                                    ln, found = pop_from_pool(m_info)
                                    if found and ln and ln not in used_in_turn:
                                        used_in_turn.add(ln)
                                        chain.append(f"{m['id']}::{ln}")
                                if chain:
                                    ai_reply = "||".join(chain)
                                else:
                                    print("-> [Skipped: pool cell still warming up - zero delay]")

                            if ai_reply:
                                stats["spoken"] += 1

                                print(f"-> Line ({stats['spoken']}): {ai_reply}")
                            else:
                                stats["skipped"] += 1
                        write_wml_reply(req_id, ai_reply)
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
                        elif event == "NEAR_DEATH":
                            if sp_rank == "LEADER":
                                chance = 85
                            elif sp_rank == "HERO":
                                chance = 85 if config["hero_chance"] > 0 else 0
                            else:
                                chance = 55 if config["regular_chance"] > 0 else 0
                        elif event == "LEVEL_UP" or sp_rank == "LEADER":
                            chance = 100
                        else:
                            base_ch = config["hero_chance"] if sp_rank == "HERO" else config["regular_chance"]
                            chance = 100 if (tg_rank == "LEADER" and base_ch > 0) else base_ch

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
