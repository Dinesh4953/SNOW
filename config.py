import os
from dotenv import load_dotenv

# Load environment variables from .env file, overriding any shell cached variables
load_dotenv(override=True)

class Config:
    SN_INSTANCE_URL = os.getenv("SN_INSTANCE_URL", "").rstrip("/")
    SN_USERNAME = os.getenv("SN_USERNAME", "admin")
    SN_PASSWORD = os.getenv("SN_PASSWORD", "")
    
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_API_1 = os.getenv("GROQ_API_1", "")
    GROQ_API_2 = os.getenv("GROQ_API_2", "")
    GROQ_API_3 = os.getenv("GROQ_API_3", "")
    GROQ_API_4 = os.getenv("GROQ_API_4", "")
    
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    
    PORT = int(os.getenv("PORT", 8000))
    HOST = os.getenv("HOST", "0.0.0.0")

    @classmethod
    def validate(cls):
        errors = []
        if not cls.SN_INSTANCE_URL:
            errors.append("SN_INSTANCE_URL is missing")
        if not cls.SN_PASSWORD:
            errors.append("SN_PASSWORD is missing")
        
        has_groq = cls.GROQ_API_KEY or cls.GROQ_API_1 or cls.GROQ_API_2 or cls.GROQ_API_3 or cls.GROQ_API_4
        
        if not has_groq:
            errors.append("At least one GROQ_API_KEY (GROQ_API_KEY, GROQ_API_1, etc.) must be provided")
        return errors
