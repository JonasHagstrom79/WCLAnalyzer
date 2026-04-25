import os
import sys
import datetime
import requests
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("WCL_CLIENT_ID")
CLIENT_SECRET = os.getenv("WCL_CLIENT_SECRET")
TOKEN_URL = "https://www.warcraftlogs.com/oauth/token"
API_URL = "https://vanilla.warcraftlogs.com/api/v2/client"

CHARACTER = "Vintersorg"
SERVER = "skullflame"
REGION = "eu"


def get_token():
    resp = requests.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                         auth=(CLIENT_ID, CLIENT_SECRET))
    resp.raise_for_status()
    return resp.json()["access_token"]


def query(token, gql):
    resp = requests.post(API_URL, json={"query": gql},
                         headers={"Authorization": f"Bearer {token}"})
    resp.raise_for_status()
    data = resp.json()
    if "errors" in data:
        for e in data["errors"]:
            print(f"  GraphQL fel: {e['message']}")
    return data


def get_recent_reports(token):
    gql = f"""
    {{
        characterData {{
            character(name: "{CHARACTER}", serverSlug: "{SERVER}", serverRegion: "{REGION}") {{
                recentReports(limit: 10) {{
                    data {{
                        code
                        title
                        startTime
                        endTime
                        zone {{ name }}
                    }}
                }}
            }}
        }}
    }}
    """
    return query(token, gql)


def get_report_fights(token, code):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                title
                startTime
                endTime
                fights(killType: Encounters) {{
                    id
                    name
                    startTime
                    endTime
                    kill
                    difficulty
                    fightPercentage
                }}
            }}
        }}
    }}
    """
    return query(token, gql)


def get_player_id(token, code):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                masterData {{
                    actors(type: "Player") {{
                        id
                        name
                        subType
                    }}
                }}
            }}
        }}
    }}
    """
    data = query(token, gql)
    actors = data["data"]["reportData"]["report"]["masterData"]["actors"]
    for a in actors:
        if a["name"].lower() == CHARACTER.lower():
            return a["id"], a["subType"]
    return None, None


def get_healing_table(token, code, start_time, end_time):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                table(dataType: Healing, startTime: {start_time}, endTime: {end_time})
            }}
        }}
    }}
    """
    return query(token, gql)


def get_casts_table(token, code, source_id, start_time, end_time):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                table(dataType: Casts, startTime: {start_time}, endTime: {end_time}, sourceID: {source_id})
            }}
        }}
    }}
    """
    return query(token, gql)


def get_buffs_on_player(token, code, target_id, start_time, end_time):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                table(dataType: Buffs, startTime: {start_time}, endTime: {end_time}, targetID: {target_id})
            }}
        }}
    }}
    """
    return query(token, gql)


def get_deaths(token, code, start_time, end_time):
    gql = f"""
    {{
        reportData {{
            report(code: "{code}") {{
                table(dataType: Deaths, startTime: {start_time}, endTime: {end_time})
            }}
        }}
    }}
    """
    return query(token, gql)


def fmt_num(n):
    return f"{n:,.0f}"


def fmt_pct(n):
    return f"{n:.1f}%"


def find_vintersorg(entries):
    for e in entries:
        if e.get("name", "").lower() == CHARACTER.lower():
            return e
    return None


def analyze_report(token, code):
    print(f"\n  Hamtar rapport {code}...")
    fights_data = get_report_fights(token, code)
    report = fights_data["data"]["reportData"]["report"]

    if not report:
        print("  Rapport hittades inte.")
        return

    title = report["title"]
    fights = report.get("fights", [])
    report_start = report["startTime"]

    if not fights:
        print("  Inga boss-encounters i denna rapport.")
        return

    print(f"\n  {title}")
    print(f"  {len(fights)} encounter(s)\n")

    vintersorg_id, vintersorg_class = get_player_id(token, code)
    if vintersorg_id:
        print(f"  Hittade {CHARACTER} som {vintersorg_class} (ID {vintersorg_id})")

    for fight in fights:
        fid = fight["id"]
        fname = fight["name"]
        killed = "KILL" if fight.get("kill") else "WIPE"
        f_start = fight["startTime"]
        f_end = fight["endTime"]
        duration_s = (f_end - f_start) / 1000

        print(f"  --- {fname} [{killed}] ({int(duration_s//60)}m {int(duration_s%60)}s) ---")

        # Healing table for this fight
        heal_data = get_healing_table(token, code, f_start, f_end)
        heal_table = heal_data["data"]["reportData"]["report"]["table"]
        healers_list = heal_table.get("data", {}).get("entries", [])

        vint = find_vintersorg(healers_list)
        if vint:
            total = vint.get("total", 0)
            overheal = vint.get("overheal", 0)
            raw = total + overheal
            oh_pct = (overheal / raw * 100) if raw > 0 else 0
            hps = total / duration_s if duration_s > 0 else 0
            rank = next((i+1 for i, e in enumerate(healers_list)
                         if e.get("name","").lower() == CHARACTER.lower()), "?")
            print(f"    Healing: {fmt_num(total)} ({fmt_num(hps)} HPS) | "
                  f"Overheal: {fmt_pct(oh_pct)} | Rank #{rank}/{len(healers_list)}")
        else:
            print(f"    {CHARACTER} hittades inte i healer-listan.")

        # Casts for this fight
        if vintersorg_id:
            cast_data = get_casts_table(token, code, vintersorg_id, f_start, f_end)
            cast_table = cast_data["data"]["reportData"]["report"]["table"]
            raw_entries = cast_table.get("data", {}).get("entries", [])

            PALADIN_SPELLS = {
                "Holy Light", "Flash of Light", "Lay on Hands", "Judgement",
                "Seal of Righteousness", "Seal of Light", "Seal of Wisdom",
                "Divine Favor", "Holy Shock", "Cleanse",
            }
            # Aggregate by name (different ranks show as separate entries)
            cast_totals: dict[str, int] = {}
            for e in raw_entries:
                name = e.get("name", "")
                if name in PALADIN_SPELLS or any(k in name for k in ["Blessing", "Judgement", "Seal"]):
                    cast_totals[name] = cast_totals.get(name, 0) + e.get("total", 0)

            if cast_totals:
                parts = [f"{n}: {v}" for n, v in cast_totals.items()]
                print(f"    Casts: {' | '.join(parts)}")

        # Buffs ON Vintersorg (consumes, blessings received)
        if vintersorg_id:
            buff_data = get_buffs_on_player(token, code, vintersorg_id, f_start, f_end)
            buff_table = buff_data["data"]["reportData"]["report"]["table"]
            buff_entries = buff_table.get("data", {}).get("auras", [])

            CONSUME_KEYWORDS = [
                "Elixir", "Flask", "Potion", "Scroll", "Juju", "Rations",
                "Firewater", "Blasted", "Smoked", "Nightfin", "Grilled",
                "Blessed Sunfruit", "Consecrated", "Brilliant Wizard",
            ]
            found_consumes = [e["name"] for e in buff_entries
                              if any(c in e["name"] for c in CONSUME_KEYWORDS)]
            if found_consumes:
                print(f"    Consumes: {', '.join(found_consumes)}")

            blessings = [e["name"] for e in buff_entries if "Blessing" in e["name"]]
            if blessings:
                print(f"    Blessings pa dig: {', '.join(blessings)}")

        print()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"Hamtar data for {CHARACTER} pa {SERVER}-{REGION}...")
    token = get_token()
    print("Inloggad mot Warcraftlogs API.")

    data = get_recent_reports(token)
    character = data["data"]["characterData"]["character"]

    if not character:
        print("Karaktaren hittades inte.")
        return

    reports = character["recentReports"]["data"]
    print(f"\nSenaste {len(reports)} raids:\n")
    for i, r in enumerate(reports):
        start = datetime.datetime.fromtimestamp(r["startTime"] / 1000)
        zone = r["zone"]["name"] if r.get("zone") else "?"
        print(f"  {i+1:2}. [{r['code']}] {zone} - {r['title']} ({start.strftime('%Y-%m-%d')})")

    if len(sys.argv) > 1:
        code = sys.argv[1].strip()
    else:
        print("\nKlistra in en rapport-kod for djupare analys (eller Enter for att avsluta):")
        code = input("> ").strip().lstrip('﻿')
    if code:
        analyze_report(token, code)


if __name__ == "__main__":
    main()
