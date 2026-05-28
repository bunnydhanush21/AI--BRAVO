import os
import asyncio
from dotenv import load_dotenv
from telethon import TelegramClient

async def main():
    load_dotenv()
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    
    if not api_id or not api_hash:
        print("❌ ERROR: TELEGRAM_API_ID and TELEGRAM_API_HASH are not set in .env")
        return
        
    session_dir = 'data/sessions'
    os.makedirs(session_dir, exist_ok=True)
    
    print("🚀 Starting Telegram Auth Flow...")
    client = TelegramClient(f'{session_dir}/bravo_intel', int(api_id), api_hash)
    
    await client.start()
    
    print("\n✅ Authentication Successful!")
    print("Session file generated at: data/sessions/bravo_intel.session")
    print("You can now run the backend Telegram listener autonomously.")
    
    await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
