import os
import sys
import django

# Add backend to path
sys.path.insert(0, os.path.abspath('backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tubepilot.settings')
django.setup()

from apps.ai_engine.providers.factory import get_ai_provider
from pydantic import BaseModel, Field

class TestReport(BaseModel):
    summary: str = Field(description="Operational summary")
    status: str = Field(description="System status")

def main():
    print("Testing get_ai_provider()...")
    provider = get_ai_provider()
    print("Provider type:", type(provider).__name__)
    print("Health check:", provider.health_check())

    prompt = "Provide a JSON status report for TubePilot AI. Set summary to 'Operational on genuine local engines' and status to 'READY'."
    result = provider.generate_structured(prompt, TestReport)
    print("Structured Output:", result)
    print("Test passed successfully!")

if __name__ == '__main__':
    main()
