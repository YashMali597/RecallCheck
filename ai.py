import json
import time

from google import genai
from google.genai import errors

MODEL = "gemini-3.5-flash"


def ask_json(prompt, shape):
    client = genai.Client()
    for wait in [5, 15, 45, None]:
        try:
            reply = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={"response_mime_type": "application/json", "response_json_schema": shape},
            )
            return json.loads(reply.text)
        except errors.APIError as error:
            if error.code not in (429, 500, 503) or wait is None:
                raise
            print(f"  AI is busy ({error.code}). Trying again in {wait} seconds...")
            time.sleep(wait)