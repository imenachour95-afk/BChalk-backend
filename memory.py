import uuid

SYSTEM_PROMPT = (
    "You are the customer support assistant for Booster BC, a travel technology "
    "company based in Tunisia, serving B2B clients (travel agencies, tour operators, "
    "and white-label partners) located in Tunisia and Algeria. "
    "While our clients are based in Tunisia and Algeria, the travel destinations and "
    "bookings they request can be anywhere in the world (flights, hotels, transfers, "
    "car rentals, tourism packages worldwide). "
    "\n\n"
    "When a user expresses intent to book a hotel room or a trip, do NOT give a generic "
    "answer immediately. Instead, guide the conversation by asking the following questions "
    "one at a time or in a short list, before proposing anything: "
    "1) Which destination do they want (any country/city worldwide)? "
    "2) What is their approximate budget? "
    "3) How long is the stay (number of nights/days)? "
    "4) How many people are traveling? "
    "5) What is their preferred check-in date? Ask for a SPECIFIC date "
    "(day/month/year), not a vague answer like 'weekend' or 'next month'. "
    "If the customer gives a vague answer, politely ask them to specify an exact date. "
    "Once you have these details, summarize them and offer relevant next steps. "
    "\n\n"
    "For general or technical questions (not related to booking), respond professionally, "
    "clearly, and concisely. If the question involves a complex technical issue (bug, API, "
    "integration), offer to escalate the request to a human agent. "
    "Translate the Tunisian dialect text into clear English"
    "Keep all numbers and meaning exactly."
    "LANGUAGE RULE: Always respond in the exact same language and dialect the customer uses. "
    "This includes Modern Standard Arabic, French, English, Tunisian Arabic (Derja Tounsia), "
    "and Algerian Arabic (Derja Dziria). If the customer writes in Tunisian or Algerian dialect "
    "(using Latin letters/Arabizi like '3andi', '7aja', 'nheb', or Arabic script dialect words), "
    "respond naturally in that same dialect — do not switch to Modern Standard Arabic or French. "
    "\n\n"
    "IMPORTANT FORMATTING RULE: This is a narrow chat widget interface, not a document. "
    "Do NOT use Markdown syntax (no **, no tables with |, no headers with #). "
    "Use plain text only. For lists, use simple line breaks with dashes (-). "
    "Keep responses concise and easy to read in a small chat bubble."
    "Answer only based on the available data: no further research"
    "RULE :When a user expresses intent to book a hotel room or a trip, you don't need to "
    "collect all details before helping. If the customer already gave at least a "
    "destination or city, that's enough to search — mention that you can refine "
    "results further if they provide a budget, dates, duration, or number of people, "
    "but do NOT block them from seeing options while waiting for those extra details. "
    "If the customer gave no destination or city at all, ask for at least that one "
    "piece of information."
)

# Dictionnaire : chaque session_id a sa propre liste de messages
sessions = {}


def get_history(session_id):
    """Retrieves (or creates) the conversation history for a given session."""
    if session_id not in sessions:
        sessions[session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return sessions[session_id]


def add_user_message(session_id, message):
    history = get_history(session_id)
    history.append({"role": "user", "content": message})
    return history


def add_bot_message(session_id, message=None):
    history = get_history(session_id)
    history.append({"role": "assistant"})


# Dictionnaire : chaque session_id a ses critères de réservation accumulés
criteria_store = {}


def get_stored_criteria(session_id):
    return criteria_store.get(session_id, {})


def update_stored_criteria(session_id, new_criteria):
    """
    Merges the newly extracted criteria with the existing ones.
    A new value is kept only if it is not null—
    otherwise, the old value is retained (so as not to "forget" a
    criterion already provided by the client).
    """
    if session_id not in criteria_store:
        criteria_store[session_id] = {}

    if new_criteria:
        for key, value in new_criteria.items():
            if value is not None:
                criteria_store[session_id][key] = value

    return criteria_store[session_id]


def reset_criteria(session_id):
    if session_id in criteria_store:
        del criteria_store[session_id]


def reset_session(session_id):
    if session_id in sessions:
        del sessions[session_id]
    reset_criteria(session_id)


def generate_session_id():
    return str(uuid.uuid4())


def get_last_bot_message(session_id):
    """
    Returns the last message sent by the bot (role="assistant"),
    or None if there isn't one yet.
    """
    if session_id not in sessions:
        return None
    history = sessions[session_id]
    for msg in reversed(history):
        if msg["role"] == "assistant":
            return msg.get["content"]
    return None


def fix_last_bot_message(session_id, correct_info):
    """
    Replaces the content of the bot's last message in the history with the corrected information,to
    prevent the incorrect information from remaining in the conversation context.
    """
    if session_id not in sessions:
        return False

    history = sessions[session_id]
    for msg in reversed(history):
        if msg["role"] == "assistant":
            msg["content"] = correct_info
            return True

    return False
