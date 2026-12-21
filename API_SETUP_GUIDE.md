# SILENT V2 — API SETUP & CREDENTIAL SECURITY GUIDE (`API_SETUP_GUIDE.md`)

## 1. First-Launch 8-Step API Configuration (`SetupOverlay`)
When you launch SILENT V2 for the first time (or click **☁ API** in the top bar):
1. **Welcome**: Review the SILENT V2 initialization banner.
2. **Select OS Profile**: Choose **Windows 10/11**, **Kali Linux**, or **macOS**.
3. **Select AI Provider**:
   - **Google Gemini** (*Default* — supports full Gemini Live Voice, Vision, and Tools). Get a key at `https://aistudio.google.com/app/apikey`.
   - **OpenAI** (`gpt-4o`, `gpt-4o-mini`). Get a key at `https://platform.openai.com/api-keys`.
   - **Anthropic Claude** (`claude-3-5-sonnet-latest`). Get a key at `https://console.anthropic.com/settings/keys`.
   - **DeepSeek** (`deepseek-chat`, `deepseek-reasoner` — text-only). Get a key at `https://platform.deepseek.com/api_keys`.
   - **Ollama (Local)** (`http://localhost:11434` — runs offline without an API key).
   - **Custom OpenAI-Compatible** (any custom REST endpoint URL + key).
4. **Enter Personal API Key**: Paste your API key into the masked password field.
5. **Select Model**: Pick your preferred model from the dropdown.
6. **Test Connection**: Click **🔌 TEST CONNECTION** to verify your configuration.
7. **Save Securely**: Click **💾 SAVE SECURELY**. Your key is encrypted via **Windows DPAPI (`CryptProtectData`)** on Windows (or PBKDF2-HMAC-SHA256 Fernet vault on Linux/macOS) and stored in `%LOCALAPPDATA%\SILENT_V2\config`.
8. **Continue**: Click **▸ CONTINUE TO SILENT V2** to enter the main command center.

## 2. Updating or Removing Your API Key
- Saved API keys are **never** displayed in full plaintext—only a masked preview (e.g., `AIza••••••••9988`) is shown in the placeholder/status badge.
- To **update** your key, type a new key into the input box and click **💾 SAVE SECURELY**.
- To **remove** your saved key completely from disk and memory, click **🗑 REMOVE KEY**.
