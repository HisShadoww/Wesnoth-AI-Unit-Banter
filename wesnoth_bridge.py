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
    "language": "English",
    "regular_chance": 45,
    "hero_chance": 75,
    "regular_death_chance": 65,
    "hero_epic_once": True,
    "leader_defend_reply": True,
    "level_up_reply": True,
    "custom_style_prompt": ""
}

recent_lines = deque(maxlen=15)
hero_spoken_epic = set()
stats = {"spoken": 0, "skipped": 0}

ARCHETYPES = [
    "boastful brawler who loves showing off in front of the ranks and exaggerating exploits",
    "grumpy veteran constantly complaining about the weather, mud, commanders, and lack of rest",
    "grim cynic with dark humor who greets every danger with a wry smirk",
    "hot-headed, reckless daredevil charging straight into the thick of battle",
    "cold-blooded professional who speaks curtly, practically, and strictly to the point",
    "nervous rookie talking loudly to hype themselves up and hide shaking knees",
    "pompous noble warrior obsessed with honor, chivalry, and martial duty",
    "sarcastic mocker who loves ridiculing enemies' appearance and clumsiness",
    "superstitious soldier seeing bad omens and curses in every shadow"
]

MINDLESS_TYPES = {
    "Walking Corpse", "Soulless", "Skeleton", "Skeleton Archer",
    "Revenant", "Draug", "Bone Shooter", "Banebow", "Ghost", "Wraith", "Spectre"
}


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


def ask_int(prompt: str, default_val: int) -> int:
    while True:
        raw = input(f"{prompt} [Enter = {default_val}]: ").strip()
        if raw == "":
            return default_val
        if raw.isdigit() and 0 <= int(raw) <= 100:
            return int(raw)
        print("Please enter a whole number between 0 and 100.")


def setup_config() -> dict:
    saved = load_json(CONFIG_FILE, None)
    if saved and isinstance(saved, dict):
        cfg = {**DEFAULT_CONFIG, **saved}
        epic_txt = "Once per scenario + vs Leaders" if cfg["hero_epic_once"] else "Every attack"
        def_txt = "Yes" if cfg["leader_defend_reply"] else "No"
        lvl_txt = "Yes" if cfg["level_up_reply"] else "No"
        style_txt = cfg["custom_style_prompt"] if cfg["custom_style_prompt"] else "(default)"
        print("\nSaved configuration found:")
        print(f"  - Dialogue language: {cfg['language']}")
        print(f"  - Regular units talk chance: {cfg['regular_chance']}%")
        print(f"  - Officers / Heroes (HERO) talk chance: {cfg['hero_chance']}%")
        print(f"  - Regular units death speech chance: {cfg['regular_death_chance']}%")
        print(f"  - Long dramatic speeches for HERO: {epic_txt}")
        print(f"  - Leader retort when attacked: {def_txt}")
        print(f"  - Triumph speech on Level Up: {lvl_txt}")
        print(f"  - Custom style / tone: {style_txt}")
        print(f"  - Local LLM API URL: {cfg['llm_url']}")
        choice = input("\n[Enter] - load saved | [D] - reset to defaults | [N] - configure manually: ").strip().lower()
        if choice == "":
            return cfg
        if choice == "d":
            save_json(CONFIG_FILE, DEFAULT_CONFIG)
            return DEFAULT_CONFIG.copy()
    else:
        print("\nFirst run! Press [Enter] for recommended defaults or [N] to customize.")
        choice = input("[Enter] - defaults (recommended) | [N] - configure manually: ").strip().lower()
        if choice != "n":
            save_json(CONFIG_FILE, DEFAULT_CONFIG)
            return DEFAULT_CONFIG.copy()

    print("\n--- Manual Configuration (Press Enter to keep default) ---")
    lang_raw = input(f"Dialogue language (free text, e.g. English, Russian, German) [Enter = {DEFAULT_CONFIG['language']}]: ").strip()
    language = lang_raw if lang_raw else DEFAULT_CONFIG["language"]

    reg_ch = ask_int("Talk chance for regular soldiers (0-100%)", DEFAULT_CONFIG["regular_chance"])
    hero_ch = ask_int("Talk chance for officers / HERO units (0-100%)", DEFAULT_CONFIG["hero_chance"])
    death_ch = ask_int("Death speech chance for regular soldiers (0-100%)", DEFAULT_CONFIG["regular_death_chance"])

    epic_raw = input("Limit long HERO speeches to 1st attack per scenario + vs Leaders? [Y/n, Enter = Y]: ").strip().lower()
    epic_once = (epic_raw != "n")

    def_raw = input("Should Leaders retort when attacked in defense? [Y/n, Enter = Y]: ").strip().lower()
    leader_def = (def_raw != "n")

    lvl_raw = input("Generate triumph speech when a unit levels up? [Y/n, Enter = Y]: ").strip().lower()
    level_up = (lvl_raw != "n")

    style_raw = input("Custom style / tone (e.g. 'grimdark', 'dry humor', Enter = empty/default): ").strip()
    url_raw = input(f"Local LLM API URL [Enter = {DEFAULT_CONFIG['llm_url']}]: ").strip()
    llm_url = url_raw if url_raw else DEFAULT_CONFIG["llm_url"]

    new_cfg = {
        "llm_url": llm_url,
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


print("=== AI Unit Banter Bridge v3.7 for Battle for Wesnoth ===")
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
        "max_tokens": max_tokens,
        "reasoning_effort": "none"
    }
    req_data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        config["llm_url"],
        data=req_data,
        headers={"Content-Type": "application/json"},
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
    except urllib.error.URLError as e:
        print(f"LLM API connection error: {e}")
        return ""
    except Exception as e:
        print(f"LLM request error: {e}")
        return ""


def generate_vip_persona(name: str, unit_type: str, race: str, rank: str, scen_id: str, scen_name: str) -> str:
    style_hint = ""
    if config.get("custom_style_prompt"):
        style_hint = f" Style / tone requirement: {config['custom_style_prompt']}."

    sys_p = (
        "Do not output chain-of-thought or reasoning. Write a very short roleplay character profile "
        "(strictly 1 sentence, under 22 words) for a Battle for Wesnoth character based on scenario lore: "
        f"their personality and dramatic speaking style.{style_hint}"
    )
    usr_p = (
        f"Scenario: {scen_name} ({scen_id}). "
        f"Character: {name} ({rank}, class: {unit_type}, race: {race}). Profile:"
    )
    bio = call_llm_raw(sys_p, usr_p, max_tokens=95, temp=0.7)
    if bio:
        return bio
    return "charismatic and dramatic commander speaking with authority and conviction"


def get_or_create_persona(info: dict) -> tuple[str, str]:
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_race = info.get("SP_RACE", "unknown")
    sp_rank = info.get("SP_RANK", "REGULAR")
    scen_id = info.get("SCEN_ID", "default")
    scen_name = info.get("SCEN_NAME", "Battle")

    if sp_type in MINDLESS_TYPES:
        return "", "mindless undead: cannot speak coherently, only hisses, rasps, or mutters broken words about cold, bones, and flesh"

    if sp_name == "Unnamed":
        return "", f"nameless rank-and-file soldier ({sp_type}, race {sp_race}), speaks plainly and roughly true to their kind"

    db_key = f"{scen_id}::{sp_id}::{sp_name}"

    if db_key not in personas:
        if sp_rank in ("LEADER", "HERO"):
            print(f"   [VIP Lore] Generating profile for {sp_name} ({sp_rank})...")
            trait = generate_vip_persona(sp_name, sp_type, sp_race, sp_rank, scen_id, scen_name)
        else:
            trait = random.choice(ARCHETYPES)
        personas[db_key] = {
            "name": sp_name,
            "type": sp_type,
            "rank": sp_rank,
            "persona": trait
        }
        save_json(PERSONAS_FILE, personas)
        print(f"   [Persona: {sp_name} | {sp_rank}] {trait}")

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


def get_wound_note(hp_str: str) -> str:
    try:
        cur, mx = map(int, hp_str.split("/"))
        if mx > 0 and cur > 0:
            ratio = cur / mx
            if ratio <= 0.30:
                return " [CONDITION: YOU ARE CRITICALLY WOUNDED AND BARELY STANDING! Speak through pain, rasps, or desperation—do not boast!]"
            elif ratio <= 0.60:
                return " [CONDITION: You are already wounded and battered in combat.]"
    except Exception:
        pass
    return ""


def build_reply(info: dict) -> str:
    event = info.get("EVENT", "ATTACK")
    sp_id = info.get("SP_ID", "unknown")
    sp_name = info.get("SP_NAME", "Unnamed")
    sp_type = info.get("SP_TYPE", "Unit")
    sp_race = info.get("SP_RACE", "unknown")
    sp_rank = info.get("SP_RANK", "REGULAR")
    sp_lvl = info.get("SP_LVL", "1")
    sp_hp = info.get("SP_HP", "?/?")

    tg_name = info.get("TG_NAME", "Unnamed")
    tg_type = info.get("TG_TYPE", "Unit")
    tg_race = info.get("TG_RACE", "unknown")
    tg_rank = info.get("TG_RANK", "REGULAR")
    tg_hp = info.get("TG_HP", "?/?")

    scen_id = info.get("SCEN_ID", "unknown")
    scen_name = info.get("SCEN_NAME", "Battle")
    weapon = info.get("WEAPON", "weapon")
    tod = info.get("TOD", "day")
    terrain = info.get("TERRAIN", "flat")
    turn = info.get("TURN", "1")

    db_key, persona = get_or_create_persona(info)
    hero_scen_key = f"{scen_id}::{sp_id}"
    wound_note = "" if event in ("DEATH", "LEVEL_UP") else get_wound_note(sp_hp)

    if event == "LEVEL_UP":
        if sp_rank in ("LEADER", "HERO"):
            style_rule = (
                f"THE CHARACTER JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "Deliver a triumphant, inspiring commander speech (2-3 sentences, 25-38 words) in first person: "
                "celebrate newfound strength, rally your troops, and swear victory!"
            )
            tokens_limit = 190
        else:
            style_rule = (
                f"THE SOLDIER JUST LEVELED UP TO RANK {sp_lvl} ({sp_type})! "
                "Deliver one vivid, proud exclamation (10-16 words) in first person about growing stronger in battle."
            )
            tokens_limit = 95
    elif event == "DEATH":
        style_rule = (
            "THE CHARACTER IS DYING! They just took a FATAL BLOW, are collapsing to the ground, and CANNOT fight back or kill the enemy! "
            "Deliver their final dying words (10-18 words): a death rattle, a curse upon their killer, or a farewell to comrades."
        )
        tokens_limit = 110
    elif event == "DEFEND_LEADER":
        style_rule = (
            "AN ENEMY IS ATTACKING YOU (THE LEADER)! You are taking a blow in defense. "
            "Deliver an authoritative, arrogant, or furious Leader retort (2-3 sentences, 25-35 words), "
            "mocking the attacker's insolence or promising swift doom."
        )
        tokens_limit = 180
    else:
        is_epic = False
        if sp_rank == "LEADER" or tg_rank == "LEADER":
            is_epic = True
        elif sp_rank == "HERO":
            if not config["hero_epic_once"] or hero_scen_key not in hero_spoken_epic:
                is_epic = True
                hero_spoken_epic.add(hero_scen_key)

        if sp_rank == "LEADER" or tg_rank == "LEADER":
            style_rule = (
                "THIS CLASH INVOLVES AN ARMY LEADER! "
                "Deliver a grand, commanding, dramatic warlord speech (3 sentences, 30-45 words) in first person! "
                "Speak of fate, honor, vengeance, and crushing the enemy commander."
            )
            tokens_limit = 210
        elif sp_rank == "HERO":
            if is_epic:
                style_rule = (
                    "YOU ARE A NAMED OFFICER AND VETERAN OF THE SQUAD! This is your spotlight moment in battle. "
                    "Deliver a vivid, dramatic commander speech (3 sentences, 28-40 words) in first person: "
                    "rally nearby soldiers, shout a battle cry, or issue a bold challenge to the foe!"
                )
                tokens_limit = 190
            else:
                style_rule = (
                    "You are a veteran officer. Deliver a punchy, confident tactical remark (12-18 words) "
                    "with a hint of leadership or addressing your squad."
                )
                tokens_limit = 105
        else:
            style_rule = (
                "You are an ordinary rank-and-file soldier. Deliver ONE short, lively, gritty battle cry (7-11 words) "
                "strictly from your own perspective, without long speeches."
            )
            tokens_limit = 75

    lang = config.get("language", "English")
    custom_style = ""
    if config.get("custom_style_prompt"):
        custom_style = f"4. ADDITIONAL STYLE / TONE REQUIREMENT: {config['custom_style_prompt']}.\n"

    system_prompt = (
        f"Do not output reasoning or plans. Write ONLY the character's spoken dialogue in {lang}. "
        "You voice characters in the medieval fantasy tactics game Battle for Wesnoth.\n"
        "RULES:\n"
        "1. Speak STRICTLY in first person as the character listed under 'SPEAKING NOW'. Never confuse yourself with the opponent!\n"
        f"2. {style_rule}\n"
        "3. FORBIDDEN: Do not use modern anachronisms (no popcorn, carnivals, etc.) and do not start lines with "
        "'Your spells', 'Too much', 'Too little', or 'Let us see how'. No quotation marks and no asterisks.\n"
        f"{custom_style}"
    )

    history_block = ""
    if recent_lines:
        history_block = "\nRecent lines in this battle (DO NOT REPEAT THESE): " + " | ".join(recent_lines)

    opponent_block = (
        "OPPONENT: None (self advancement)"
        if event == "LEVEL_UP"
        else f"OPPONENT: {tg_name} (rank: {tg_rank}, class: {tg_type}, race: {tg_race}, HP: {tg_hp}) | Weapon: {weapon}"
    )

    user_prompt = (
        f"Mission context: scenario '{scen_name}' (ID: {scen_id}), turn {turn}, time of day: {tod}, terrain: {terrain}\n"
        f"Event: {event}\n"
        f"SPEAKING NOW (YOUR ROLE): {sp_name} (rank: {sp_rank}, level: {sp_lvl}, class: {sp_type}, race: {sp_race}, HP: {sp_hp}){wound_note}\n"
        f"YOUR PERSONALITY & PROFILE: {persona}\n"
        f"{opponent_block}"
        f"{history_block}\n"
        f"Direct spoken line in {lang}:"
    )

    reply = call_llm_raw(system_prompt, user_prompt, max_tokens=tokens_limit, temp=0.88)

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

                    if event == "DEFEND_LEADER" and not config["leader_defend_reply"]:
                        stats["skipped"] += 1
                        ai_reply = ""
                    elif event == "LEVEL_UP" and not config["level_up_reply"]:
                        stats["skipped"] += 1
                        ai_reply = ""
                    else:
                        if event == "DEATH":
                            chance = 100 if sp_rank in ("LEADER", "HERO") else config["regular_death_chance"]
                        elif event in ("DEFEND_LEADER", "LEVEL_UP") or sp_rank == "LEADER" or tg_rank == "LEADER":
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
