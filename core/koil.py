from langchain_groq import ChatGroq
from core.personality import KoilPersonality
from core.config import Config

class Koil:
    def __init__(self):
        self.personality = KoilPersonality()
        
        self.llm = ChatGroq(
            model=Config.DEFAULT_MODEL,
            groq_api_key=Config.GROK_API_KEY,
            temperature=0.75,
            max_tokens=1024
        )
        
        print("Koil v1 - Systems online.")

    def respond(self, user_input: str) -> str:
        system_prompt = self.personality.get_system_prompt()
        
        messages = [
            ("system", system_prompt),
            ("human", user_input)
        ]
        
        response = self.llm.invoke(messages)
        return response.content