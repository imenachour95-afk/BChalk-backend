from flask import Flask, request, jsonify, render_template

import requests
import os
from dotenv import load_dotenv
from flask_cors import CORS
import memory
import extract_keywords as extract_module  # On importe le module extract-keywords
import corrections
import correction_detector

load_dotenv()

app = Flask(__name__)
CORS(app)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
corrections.init_db()


def all_criteria_filled(criteria):
    if not criteria:
        return False
    required_fields = ["destination", "budget", "duration", "people", "check_in_date"]
    return all(criteria.get(field) is not None for field in required_fields)


def build_grounding_block(relevant_corrections):
    if not relevant_corrections:
        return ""
    lines = ["RÈGLES CORRECTIVES CONNUES (à respecter absolument):"]
    for c in relevant_corrections:
        lines.append(
            f'- Ne dis JAMAIS "{c["wrong_info"]}". La bonne information est: "{c["correct_info"]}".'
        )
    return "\n".join(lines)


def has_enough_criteria(criteria):
    """
    'Book' intent needs the important details (dates, budget, people) before
    searching. 'Browse' intent (or no clear intent) can search as soon as a
    destination/city is known.
    """
    if not criteria:
        return False
    if not (criteria.get("destination") or criteria.get("city")):
        return False

    intent = criteria.get("intent")
    if intent == "book":
        # el client 7ajتها reservation réelle -> lezmou el essentiel el 9bal ma tsayer el recherche
        return bool(
            criteria.get("check_in_date")
            and criteria.get("duration")
            and criteria.get("people")
        )
    # browse wella intent mahouch precis -> destination/city kifi
    return True


@app.route('/')
def home():
    return render_template('landing.html')


@app.route('/chat.html')
def chat_page():
    return render_template('chat.html')


@app.route("/chat", methods=["POST"])
def chat():
    data_in = request.json
    user_message = data_in.get("message", "")
    session_id = data_in.get("session_id") or memory.generate_session_id()

    last_bot_response = memory.get_last_bot_message(session_id)
    correction_result = correction_detector.detect_correction(last_bot_response, user_message)

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    if correction_result.get("is_correction"):
        corrections.add_correction(
            keywords=correction_result.get("keywords", []),
            wrong_info=correction_result.get("wrong_info", ""),
            correct_info=correction_result.get("correct_info", ""),
        )
        memory.fix_last_bot_message(session_id, correction_result.get("correct_info", ""))
        memory.add_user_message(session_id, user_message)

        # Re-extraction bech el criteria_store yetsala7 tani (mch bark el history)
        updated_history = memory.get_history(session_id)
        raw_criteria = extract_module.extract_booking_criteria(updated_history)
        raw_criteria = extract_module.detect_destination_fallback(updated_history, raw_criteria)
        memory.update_stored_criteria(session_id, raw_criteria)

        # Appel LLM bech yrodd jawab naturel, yaddi el correction w ykamal
        corrected_history = memory.get_history(session_id)
        payload_correction = {
            "model": "openai/gpt-oss-20b",
            "messages": corrected_history
        }
        response_correction = requests.post(GROQ_API_URL, headers=headers, json=payload_correction)
        data_correction = response_correction.json()

        try:
            corrected_reply = data_correction["choices"][0]["message"]["content"]
            memory.add_bot_message(session_id, corrected_reply)
            return jsonify({
                "reply": corrected_reply,
                "session_id": session_id,
                "correction_saved": True
            })
        except (KeyError, IndexError):
            return jsonify({"error": "Erreur lors de la génération", "details": data_correction}), 500

    history = memory.add_user_message(session_id, user_message)

    # Extraction des critères en parallèle
    raw_criteria = extract_module.extract_booking_criteria(history)
    raw_criteria = extract_module.detect_destination_fallback(history, raw_criteria)
    criteria = memory.update_stored_criteria(session_id, raw_criteria)

    context_keywords = [str(v).lower() for v in criteria.values() if v] if criteria else []
    relevant_corrections = corrections.get_relevant_corrections(context_keywords)
    grounding_block = build_grounding_block(relevant_corrections)

    messages_to_send = history.copy()
    if grounding_block:
        messages_to_send = [{"role": "system", "content": grounding_block}] + messages_to_send

    # 1. Appel normal au LLM pour la conversation
    payload = {"model": "openai/gpt-oss-20b", "messages": messages_to_send}
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    response = requests.post(GROQ_API_URL, headers=headers, json=payload)
    data = response.json()
    try:
        bot_reply = data["choices"][0]["message"]["content"]
        memory.add_bot_message(session_id)
    except (KeyError, IndexError):
        return jsonify({"error": "The service is temporarily overloaded; please try again in a few minutes.", "details": data}), 500
    # hotels_found = None

    # if has_enough_criteria(criteria):
    #     hotels_found = extract_module.search_hotels(criteria)
    #     final_reply = extract_module.format_hotels_response(hotels_found, criteria)
    #     memory.add_bot_message(session_id, final_reply)
    #     return jsonify({
    #         "reply": final_reply,
    #         "session_id": session_id,
    #         "hotels": hotels_found
    #     })

    # return jsonify({"reply": bot_reply_prefix + bot_reply, "session_id": session_id, "criteria": criteria})

    hotels_found = None

    debug_info = f"[DEBUG criteria: {criteria} | has_enough: {has_enough_criteria(criteria)}]"

    if has_enough_criteria(criteria):
        hotels_found = extract_module.search_hotels(criteria)
        debug_info += f" [hotels_found: {len(hotels_found) if hotels_found else 0}]"

        last_user_message = user_message

        results_prompt = (
            f"Based on the collected criteria {criteria}, here are the matching options "
            f"from our database: {hotels_found}. "
            "Present these options to the customer in a clear, friendly way. "
            f"IMPORTANT: Respond in the exact same language as this customer message: \"{last_user_message}\". "
            "Do not switch to English unless the customer wrote in English."
            "IMPORTANT: You must use ONLY the data provided above. Never invent hotel names, "
            "prices, or locations that are not explicitly present in the data. "
            "If some criteria (budget, dates, duration, number of people) were not specified, "
            "that's fine — just present the available options and mention that they can narrow "
            "the search further by giving more details if they want. "
            "If the list is empty, say no options match for the given criteria and suggest the "
            "customer try a different city, country spelling, or adjust budget/dates if provided. "
            "RULE: you must use only the database that exist, no further research"
        )

        messages_for_results = messages_to_send.copy()
        messages_for_results.append({"role": "user", "content": results_prompt})
        payload["messages"] = messages_for_results

        response2 = requests.post(GROQ_API_URL, headers=headers, json=payload)
        data2 = response2.json()
        try:
            final_reply = data2["choices"][0]["message"]["content"]
            memory.add_bot_message(session_id, final_reply)
            print(debug_info)  # Yban fel terminal biss, mchi lel client
            return jsonify({
                "reply": final_reply,
                "session_id": session_id,
                "hotels": hotels_found
            })
        except (KeyError, IndexError):
            debug_info += f" [ERREUR appel 2: {data2}]"

    print(debug_info)

    return jsonify({"reply": bot_reply, "session_id": session_id, "criteria": criteria})


@ app.route("/reset", methods=["POST"])
def reset():
    session_id = request.json.get("session_id")
    memory.reset_session(session_id)
    return jsonify({"status": "conversation reset"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
