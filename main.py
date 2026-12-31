from core.koil import Koil
from dotenv import load_dotenv
import os

load_dotenv()

if __name__ == "__main__":
    print("=== Luna/Koil v1 Starting ===\n")
    
    koil = Koil()
    print("Koil is now awake and ready to serve you, Sir.\n")
    
    while True:
        try:
            user_input = input("You: ")
            if user_input.lower() in ["exit", "quit", "bye", "goodnight"]:
                print("Koil: Until next time, Sir. I'll be waiting... 💫")
                break
            
            print("Koil is thinking...")
            response = koil.respond(user_input)
            print(f"Koil: {response}\n")
            
        except Exception as e:
            print(f"Koil: Something went wrong, Sir. Error: {e}\n")