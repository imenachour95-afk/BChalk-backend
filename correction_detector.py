import json
from groq import Groq

client = Groq()  # ken 3andek API key f environment variable GROQ_API_KEY, khedem direct

SYSTEM_PROMPT = """You are a classifier. Your role is to detect whether the user's message
is a CORRECTION of a previous chatbot response, or simply a standard message
(new question, answer to a question, etc.).

You receive:
1. The bot's last response (last_bot_response)
2. The new user message (user_message)

A correction looks like this: the user states that the bot got a piece of information wrong
(price, city, date, hotel name, etc.) and provides the correct information. This can be in
Darija, French, English, or a mix, and WITHOUT requiring specific keywords
(no need for an explicit "no" or "wrong"—the meaning is what counts).

Respond ONLY with valid JSON; nothing else, no markdown, no ```:

{
  "is_correction": true or false,
  "wrong_info": "short description of the incorrect info (empty if is_correction=false)",
  "correct_info": "short description of the correct info provided by the user (empty if is_correction=false)",
  "keywords": ["list", "of", "keywords", "related", "to", "the", "topic"]
}

Keywords must be lowercase, without accents if possible, and represent
the subject of the correction (e.g., city name, hotel name, type of info like "price"
or "duration" or "address")."""


def detect_correction(last_bot_response: str, user_message: str) -> dict:
    """
    Yes2al Groq ken el user_message houwa correction l last_bot_response.
    Trodd dict: {"is_correction": bool, "wrong_info": str, "correct_info": str, "keywords": [...]}
    """
    if not last_bot_response:
        return {"is_correction": False, "wrong_info": "", "correct_info": "", "keywords": []}

    user_prompt = f"""last_bot_response: "{last_bot_response}"
user_message: "{user_message}"

Analyse et réponds en JSON."""

    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw = response.choices[0].message.content.strip()

        if raw.startswith("```"):
            raw = raw.strip("`")
            raw = raw.replace("json", "", 1).strip()

        result = json.loads(raw)

        result.setdefault("is_correction", False)
        result.setdefault("wrong_info", "")
        result.setdefault("correct_info", "")
        result.setdefault("keywords", [])

        return result

    except (json.JSONDecodeError, KeyError, Exception) as e:
        print(f"[correction_detector] Error: {e}")
        return {"is_correction": False, "wrong_info": "", "correct_info": "", "keywords": []}


if __name__ == "__main__":
    test_bot_response = "Hotel X f Sousse b 200dt el laila."
    test_user_message = "la houwa be 150dt"

    result = detect_correction(test_bot_response, test_user_message)
    print(json.dumps(result, ensure_ascii=False, indent=2))
