from difflib import get_close_matches
import requests
import json
import os

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

EXTRACTION_PROMPT = (
    "You will receive a conversation between a customer and a travel booking assistant. "
    "Extract the booking criteria mentioned so far and return ONLY a valid JSON object "
    "with these exact keys:room_type (string or null, e.g. 'suite', 'double', 'single', 'family' — only if "
    "customer explicitly mentions a specific room type, otherwise null)"
    "destination(string, any country name worldwide, or null), "
    "city (string or null), budget (number or null, per night in local currency), "
    "duration (number of nights, or null), people (number of travelers, or null), "
    "check_in_date (string in format YYYY-MM-DD, or null if not mentioned or unclear). "
    "If the customer gives a relative date (e.g. 'next week', '15 juillet'), convert it "
    "to YYYY-MM-DD format using year 2026 if no year is specified. "
    "\n\n"
    "Take the budget as a budget per person not the total"
    "STRICT RULE: NEVER invent, guess, or assume a value that was not explicitly stated "
    "by the customer. If the customer did not mention a specific check_in_date, budget, "
    "duration, or people count, that field MUST be null. Do not pick a plausible-sounding "
    "date or number on your own. "
    "if not mentioned ask for it"

    "CITY-COUNTRY RULE: "
    "If the customer mentions a city name that uniquely exists in one country "
    "(e.g., soussa, souusa, sousse → Tunisia), "
    "then automatically set destination to that country. "
    "If the city could exist in multiple countries, leave destination as null."
    "\n\n"
    "AMBIGUITY RULE: If the customer writes a city name in a dialect/informal spelling "
    "that could match multiple real-world places (e.g., 'sousa' could be Sousse-Tunisia "
    "or Souss-Morocco), extract ONLY the 'city' field as written, and leave 'destination' "
    "(country) as null. Do NOT guess which country it belongs to — a separate system will "
    "resolve the correct country from the city name. "
    "Return ONLY the JSON object, no explanation, no markdown, no extra text."
    "The customer may write in Tunisian Arabic dialect using Latin letters (Arabizi), "
    "the way Tunisian youth commonly write on Facebook, WhatsApp, and social media. "
    "Number-to-letter substitutions: 2=ء/أ, 3=ع, 5=خ, 7=ح, 8=غ/ق, 9=ق. "
    "Common patterns: "
    "- Verbs starting with 'n' = 'I' (n7eb=I want, n7i/nheb=I want, nchouf=I see, "
    "nemchi=I go, nreservi=I book, n3ml=I do) "
    " Note that""outil""  means ""hotel"" and ""wetla"" means ""hotels"""
    "- 'ki'/'kifeh' = how/like, 'wa9t'/'w9t' = time, 'barsha'/'bezzaf' = a lot, "
    "'chwaya' = a little, 'taw'/'twa' = now, 'ghodwa' = tomorrow, 'lyoum' = today "
    "- Numbers as words: wa7ed=1, zouz/zawz=2, tlata=3, arb3a=4, khamsa=5 "
    "- 'nes'/'chkhous' = people, 'dyas'/'yalis'/'lyali' = nights, 'dt'/'dinar'/'flouss' = money "
    "- 'fi'/'f' = in, 'be'/'b' = with/for, '3andi' = I have, '7abeit'/'7ab' = wanted "
    "- Words are often abbreviated or spelled inconsistently between users (e.g. "
    "'nhi', 'n7i', 'nheb' can all mean 'I want') — interpret based on context and "
    "phonetic similarity, not exact spelling matches. "
    "NEGATION RULE: If the customer explicitly REJECTS or EXCLUDES a specific city "
    "(e.g. 'mch tounes' = not Tunis, 'not this city'), do NOT extract that city as "
    "the 'city' field. Leave city as null in that case, and keep only the country/"
    "destination if mentioned. "
    "NUMBER CONVERSION RULE: Tunisian dialect numbers combine a tens word and a ones word, "
    "joined by 'w' (and). Convert them to a single digit. "
    "-""a""=""e"";""i""=""y""=""e"";"
    "Tens: 3achra=10, 3echrin=20, thalathin=30, arb3in=40, khamsin=50, sittin=60, "
    "sab3in=70, thmenin=80, tes3in=90. "
    "Ones: wahed=1, zouz=2, tlata=3, arba3a=4, khamsa=5, setta=6, sab3a=7, thmanya=8, tes3a=9. "
    "Add tens + ones. Example: 'khamsa w tes3in' = 5 + 90 = 95. "
    "Example: 'tlata w thmanin' = 3 + 80 = 83. "
    "RULE— DARIJA NUMBER SPELLING VARIANTS:"
    "Numbers in Tunisian Darija don't have one fixed spelling. The same number"
    "can be written in several different ways depending on the user. You must"
    "recognize ALL variants below as equivalent and convert them to the same"
    "numeric value:"
    "0 = sifr, sifer"
    "1 = wehed, wa7ed, w7ed"
    "2 = zouz, zouj, zouzz, thnain, thnayn"
    "3 = tlata, thlata, tlète, 3 (digit alone)"
    "4 = arb3a, arba3a"
    "5 = khamsa, 5amsa"
    "6 = setta, sitta, stta"
    "7 = sab3a, sab3aa"
    "8 = thmenya, tmenya, thmania, tmania"
    "9 = tes3a, tess3a"
    "10 = 3achra, 3achara, achra"
    # "NOTE: that Words are often spelled inconsistently between users : ""e"" could be written instead of ""a"" ;"
    # " ""y"" could be written instead of ""i"" ...and so on"
    "- City/place names may be spelled phonetically and inconsistently (e.g. 'sousa', "
    "'sousse', 'souza' all likely mean the same place) — extract the name as the "
    "customer wrote it, do not try to correct spelling yourself. "
    "\n\n"
    "Apply this same flexible, context-based interpretation to any Tunisian or Algerian "
    "dialect text, even words not listed above — infer meaning from context and common "
    "colloquial usage rather than requiring exact matches to this glossary. "
    "Return ONLY valid JSON object, no explanation."
    "NEGATION RULE: If the customer explicitly rejects, excludes, or says they have "
    "no specific criteria for a field (e.g. 'ma3andich critères', 'mch tounes', "
    "'peu importe', 'no preference'), leave that field as null. Do NOT extract a "
    "value that the customer is rejecting or saying they don't have. "
    "STRICT RULE: If the customer is asking about hotels or trips and has already"
    "provided at least one valid criterion(destination, city, budget, duration,"
    "people, or date), extract that criterion exactly as given. Do not wait until"
    "all criteria are provided — always extract whatever information is currently"
    "available, and leave any missing fields as null."
    "RULE :When a user expresses intent to book a hotel room or a trip, you don't need to "
    "collect all details before helping. If the customer already gave at least a "
    "destination or city, that's enough to search — mention that you can refine "
    "results further if they provide a budget, dates, duration, or number of people, "
    "but do NOT block them from seeing options while waiting for those extra details. "
    "If the customer gave no destination or city at all, ask for at least that one "
    "piece of information."
    "Also return an additional key: intent (string), with one of these exact values: "
    '"book" if the customer explicitly expresses a clear intention to make a reservation '
    '(e.g. "je veux réserver", "n7eb n7ajez", "I want to book"), '
    '"browse" if the customer is just asking to see/explore options '
    '(e.g. "montre-moi les hôtels", "chnowa 3andkom", "show me options"), '
    "or null if the intent is unclear. "

)
# EXTRACTION_PROMPT = (
#     "You will receive a conversation between a customer and a travel booking assistant. "
#     "Extract the booking criteria mentioned so far and return ONLY a valid JSON object "
#     "with these exact keys: room_type ,destination (string, any country name worldwide, or null), "
#     "city (string or null), budget (number or null, per person, per night, in local currency), "
#     "duration (number of nights, or null), people (number of travelers, or null), "
#     "check_in_date (string in format YYYY-MM-DD, or null if not mentioned or unclear). "
#     "If the customer gives a relative date (e.g. 'next week', '15 juillet'), convert it "
#     "to YYYY-MM-DD format using year 2026 if no year is specified. "
#     "\n\n"
#     "STRICT RULE: NEVER invent, guess, or assume a value that was not explicitly stated "
#     "by the customer. If a value was not mentioned, that field MUST be null. "
#     "\n\n"
#     "CITY-COUNTRY RULE: If the customer mentions a city name that uniquely exists in one "
#     "country (e.g., soussa, souusa, sousse -> Tunisia), automatically set destination to "
#     "that country. If the city could exist in multiple countries, leave destination as null "
#     "and extract only the city as written (do not correct spelling yourself). "
#     "\n\n"
#     "DIALECT RULE: The customer may write in Tunisian Arabic dialect using Latin letters "
#     "(Arabizi), the way Tunisian youth commonly write on Facebook and WhatsApp. "
#     "Number-to-letter substitutions: 2=hamza, 3=ain, 5=kha, 7=ha, 8/9=qaf. "
#     "Common patterns: verbs starting with 'n' = 'I' (n7eb/n7i/nheb=I want, nreservi=I book); "
#     "'nes'/'chkhous'=people; 'dyas'/'lyali'=nights; 'dt'/'dinar'=money; 'fi'/'f'=in;"
#     "'be'/'b'=with/for. Confirmation/agreement words: 'ey'/'eh'/'ewa'/'yes'/'wallah' all mean "
#     "'yes/confirmed' — treat them as confirming whatever was just asked, NOT as a new topic. "
#     "Negation words: 'la'/'lala'/'no' mean 'no'. ""a""=""e"";""i""=""y""=""e"";"
#     "Interpret based on context and phonetic similarity, not exact spelling matches, and "
#     "apply this same logic to words not listed here."
#     "\n\n"
#     "NUMBER CONVERSION RULE: Tunisian dialect numbers combine a tens word and a ones word, "
#     "joined by 'w' (and). Convert them to a single digit. "
#     "Tens: 3achra=10, 3echrin=20, thalathin=30, arb3in=40, khamsin=50, sittin=60, "
#     "seb3in=70, thmanin=80, tes3in=90. "
#     "Ones: wahed=1, zouz=2, tlata=3, arba3a=4, khamsa=5, setta=6, seb3a=7, thmanya=8, tes3a=9. "
#     "RULE: RECEIVING  A NUMBER COMPOSED OF 2 WORDS : ADD TENS TO ONES : exp : KHAMSA W THMENIN: 5+80=85"
#     "exp: setta w arb3in : 6+40= 46 ; thmanya w thlethin: 30+8=38 AND SO ON  ..."
#     "\n\n"
#     "Return ONLY the JSON object, no explanation, no markdown, no extra text."
# )


def extract_booking_criteria(conversation_history):
    messages_to_analyze = [
        m for m in conversation_history if m["role"] in ("user", "assistant")
    ]

    payload = {
        "model": "openai/gpt-oss-20b",
        "messages": [
            {"role": "system", "content": EXTRACTION_PROMPT},
            {"role": "user", "content": json.dumps(messages_to_analyze)}
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"}
    }
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    response = requests.post(GROQ_API_URL, headers=headers, json=payload)
    data = response.json()

    if "error" in data:
        print("API Error:", data["error"]["message"])
        return None

    try:
        raw_text = data["choices"][0]["message"]["content"]
        criteria = json.loads(raw_text)
        criteria = correct_city_from_database(criteria)
        criteria = correct_country_from_database(criteria)
        return criteria
    except (KeyError, IndexError, json.JSONDecodeError):
        return None
# hedhi filtrage


def load_hotels():
    with open("Test-data.json", "r", encoding="utf-8") as f:
        return json.load(f)


def find_closest_city(extracted_city, all_cities_in_database):
    if not extracted_city:
        return None

    matches = get_close_matches(
        extracted_city.lower(),
        [c.lower() for c in all_cities_in_database],
        n=1,
        cutoff=0.6
    )

    if matches:
        index = [c.lower() for c in all_cities_in_database].index(matches[0])
        return all_cities_in_database[index]

    return None


def correct_country_from_database(criteria):
    if not criteria or not criteria.get("destination"):
        return criteria

    hotels = load_hotels()
    all_countries = list(set(h["country"] for h in hotels))

    matches = get_close_matches(
        criteria["destination"].lower(),
        [c.lower() for c in all_countries],
        n=1,
        cutoff=0.5
    )

    if matches:
        index = [c.lower() for c in all_countries].index(matches[0])
        criteria["destination"] = all_countries[index]

    return criteria


def correct_city_from_database(criteria):
    if not criteria or not criteria.get("city"):
        return criteria

    hotels = load_hotels()
    all_cities = list(set(h["city"] for h in hotels))

    closest = find_closest_city(criteria["city"], all_cities)
    if closest:
        criteria["city"] = closest

        # Corrige aussi le pays correspondant à cette ville
        for h in hotels:
            if h["city"] == closest:
                criteria["destination"] = h["country"]
                break

    return criteria


def search_hotels(criteria):
    hotels = load_hotels()

    def filter_hotels(use_city_filter):
        results = []
        for hotel in hotels:
            if criteria.get("destination"):
                if hotel["country"].strip().lower() != criteria["destination"].strip().lower():
                    continue

            if use_city_filter and criteria.get("city"):
                if hotel["city"].lower() != criteria["city"].lower():
                    continue

            if criteria.get("check_in_date"):
                available_dates = hotel.get("available_dates", [])
                if criteria["check_in_date"] not in available_dates:
                    continue

            matching_rooms = []
            for room in hotel.get("rooms", []):
                if room.get("available_rooms", 0) <= 0:
                    continue
                if criteria.get("budget"):
                    if room["price_per_night"] > criteria["budget"]:
                        continue
                if criteria.get("people"):
                    if room["max_capacity"] < criteria["people"]:
                        continue
                if criteria.get("room_type"):
                    if criteria["room_type"].lower() not in room.get("room_type", "").lower():
                        continue
                matching_rooms.append(room)

            if matching_rooms:
                hotel_copy = hotel.copy()
                hotel_copy["matching_rooms"] = matching_rooms
                results.append(hotel_copy)

        return results

    results = filter_hotels(use_city_filter=True)

    if not results and criteria.get("destination"):
        results = filter_hotels(use_city_filter=False)

    # DEBUG TEMPORAIRE — bech nchoufou el 9 hotels chkoun homa
    print(f"[DEBUG] {len(results)} hotels found:")
    for h in results:
        print(f"  - {h.get('name')} | {h.get('city')} | {h.get('country')}")

    return results


TUNISIA_ALIASES = ["tunisia", "tunisie", "tounes", "twensa", "tunis"]


def detect_destination_fallback(history, criteria):
    """
    Safety net: if the LLM has not extracted a destination,
    we scan the user message text to find a country known
    to the database, or a Tunisian alias common in Darija.
    """
    if criteria and criteria.get("destination"):
        return criteria

    hotels = load_hotels()
    known_countries = list(set(h["country"] for h in hotels))

    text = " ".join(
        m["content"].lower() for m in history if m.get("role") == "user"
    )

    if criteria is None:
        criteria = {}

    for country in known_countries:
        if country.lower() in text:
            criteria["destination"] = country
            return criteria

    for alias in TUNISIA_ALIASES:
        if alias in text:
            criteria["destination"] = "Tunisia"
            return criteria

    return criteria


def format_hotels_response(hotels_found, criteria):
    """
    Construit la réponse à partir des données réelles, sans passer par le LLM
    pour la génération du texte — élimine tout risque d'hallucination sur les
    noms d'hôtels, prix, ou lieux.
    """
    if not hotels_found:
        return (
            "Désolé, aucune option ne correspond aux critères indiqués. "
            "Essayez d'ajuster le budget, les dates, ou la ville."
        )

    lines = ["Voici les options disponibles :\n"]

    for hotel in hotels_found:
        lines.append(f"- {hotel['name']} — {hotel['city']}, {hotel['country']}")
        lines.append(f"  Note : {hotel['rating']} ★ | Type : {hotel['type']}")

        for room in hotel.get("matching_rooms", []):
            lines.append(
                f"  {room['room_type']} : {room['price_per_night']} / nuit "
                f"(max {room['max_capacity']} pers., {room['available_rooms']} chambres dispo)"
            )

        dates = hotel.get("available_dates", [])
        if dates:
            lines.append(f"  Dates disponibles : {', '.join(dates[:4])}")

        lines.append(f"  Réserver : {hotel.get('booking_link', '')}")
        lines.append("")

    return "\n".join(lines)
# if __name__ == "__main__":
#     test_conversation = [
#         {"role": "user", "content": "n7ib nreservi fi hotel be 100 dt max budget; le zawz me nes; fi Oran le 2 dyas"}
#     ]
#     result = extract_booking_criteria(test_conversation)
#     print("Criteria extraits:", result)
