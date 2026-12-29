import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")

try:
    from google import genai
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents="Hello, how are you?"
    )
    with open("error.log", "w") as f:
        f.write("SUCCESS\n" + response.text)
except Exception as e:
    with open("error.log", "w") as f:
        f.write(f"ERROR: {type(e)} - {str(e)}")
