import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "corrections.db")


def init_db():
    """Ycreate el table corrections ken ma mawjoudach."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS corrections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keywords TEXT NOT NULL,
            wrong_info TEXT NOT NULL,
            correct_info TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def add_correction(keywords, wrong_info, correct_info):
    """
    Tzid correction jdida fel database.
    keywords: list of strings (ex: ["sousse", "hotel_x", "prix"])
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    keywords_str = json.dumps(keywords, ensure_ascii=False)
    cursor.execute(
        "INSERT INTO corrections (keywords, wrong_info, correct_info) VALUES (?, ?, ?)",
        (keywords_str, wrong_info, correct_info),
    )
    conn.commit()
    conn.close()


def get_relevant_corrections(keywords):
    """
    Trodd corrections elli 3andhom au moins keyword wa7ed common
    m3a el keywords elli t3attaw (extracted mel conversation el 7alia).
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT keywords, wrong_info, correct_info FROM corrections")
    rows = cursor.fetchall()
    conn.close()

    keywords_lower = set(k.lower() for k in keywords)
    matches = []

    for stored_keywords_str, wrong_info, correct_info in rows:
        stored_keywords = set(k.lower() for k in json.loads(stored_keywords_str))
        if keywords_lower & stored_keywords:
            matches.append({"wrong_info": wrong_info, "correct_info": correct_info})
        if not matches:
            print("Aucune correction pertinente trouvée.")
    else:
        for i, match in enumerate(matches, start=1):
            print(f"--- Correction pertinente #{i} ---")
            print(f"  Wrong info   : {match['wrong_info']}")
            print(f"  Correct info : {match['correct_info']}")
            print()

    return matches


def get_all_corrections():
    """Utile bech tchouf kol el corrections el mawjoudin (debug)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, keywords, wrong_info, correct_info, created_at FROM corrections")
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        print("Aucune correction enregistrée.")
    else:
        for row in rows:
            correction_id, keywords_str, wrong_info, correct_info, created_at = row
            keywords = json.loads(keywords_str)

            print(f"--- Correction #{correction_id} ---")
            print(f"  Keywords     : {', '.join(keywords)}")
            print(f"  Wrong info   : {wrong_info}")
            print(f"  Correct info : {correct_info}")
            print(f"  Créée le     : {created_at}")
            print()
    return rows


if __name__ == "__main__":
    # Test rapide — run "python corrections.py" direct bech tchoufha te5dem
    init_db()
    print("Correction added.")
    print("                                                     ")
    print("-----------------ALL CORRECTIONS----------------")
    get_all_corrections()
