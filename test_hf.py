
import os
from dotenv import load_dotenv
from huggingface_hub import HfApi

load_dotenv()

token = os.getenv("HF_TOKEN")

if not token:
    print("HF_TOKEN not found. Check your .env file.")
else:
    try:
        user = HfApi().whoami(token=token)
        print("Hugging Face authentication successful!")
        print("Logged in as:", user["name"])
    except Exception as e:
        print("Authentication failed:", e)
