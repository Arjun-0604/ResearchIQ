# Complete Setup & Installation Guide

This guide covers running the **Enterprise AI Document Research Assistant** locally on Windows, macOS, Linux, or with Docker.

---

## 1. Prerequisites

- **Python**: Version `3.11` or `3.12` installed.
- **Node.js**: Version `18.0` or higher (`20+` recommended) & `npm`.
- **SQLite**: Built into Python 3 (runs in Write-Ahead Logging / WAL mode; no external database server installation required).
- **OpenRouter API Key**: A valid key from [openrouter.ai/keys](https://openrouter.ai/keys).
- *(Optional)* **Tavily API Key**: From [tavily.com](https://tavily.com) for external web search.
- *(Optional)* **Tesseract OCR**: Pre-installed in the Docker image; optional on bare-metal host (requires Tesseract + Poppler installed on your system if extracting text from scanned bitmap PDFs).

---

## 2. Environment Configuration

### Backend Configuration (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and update the values:

```env
# Database Configuration (SQLite with WAL mode)
DATABASE_URL=sqlite+aiosqlite:///./data/app.db

# JWT Secret (generate a strong key with: python -c "import secrets; print(secrets.token_hex(32))")
JWT_SECRET=your_64_character_hex_secret_key_here
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24

# OpenRouter Configuration
LLM_API_KEY=sk-or-v1-your-openrouter-api-key-here
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=meta-llama/llama-3.3-70b-instruct:free

# Vector Store & Upload Directories
# (Relative paths automatically resolve relative to the canonical backend directory)
CHROMA_PERSIST_DIRECTORY=./chroma_db
UPLOAD_DIRECTORY=./uploads
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Document Chunking
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
MAX_FILE_SIZE=20971520

# Optional Web Search
TAVILY_API_KEY=

# CORS Allowed Origins
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174
```

### Frontend Configuration (`frontend/.env`)
```env
VITE_API_URL=http://localhost:8000
```

---

## 3. Windows PowerShell Setup

### Step A: Backend
```powershell
# Navigate to the backend directory
cd backend

# Create virtual environment (if not already created)
python -m venv venv

# Set execution policy for the process
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Start backend server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
The backend API will be available at: `http://127.0.0.1:8000`  
Swagger documentation will be available at: `http://127.0.0.1:8000/docs`

### Step B: Frontend
Open a separate PowerShell window:
```powershell
# Navigate to frontend directory
cd frontend

# Install npm dependencies
npm install

# Start Vite development server
npm run dev
```
Open `http://localhost:5173` (or `http://localhost:5174`) in your browser.

---

## 4. Running Backend Tests

From the `backend` folder:
```powershell
.\venv\Scripts\pytest.exe -v
```

---

## 5. Troubleshooting Common Issues

### Database File Permissions (SQLite / data directory)
- **Symptom**: `OperationalError: unable to open database file` on backend startup.
- **Fix**: Ensure the `backend/data/` directory exists and has write permissions. On bare-metal, the application automatically creates `./data/app.db` if the folder exists. In Docker, this path is backed by the named volume `sqlite_data`.

### OpenRouter 401 "User not found"
- **Symptom**: Summarize or Chat returns `502: OpenRouter authentication failed: Invalid or missing API key`.
- **Fix**: Log in to [openrouter.ai/keys](https://openrouter.ai/keys). Ensure your account is active, generate a brand new key, paste it into `backend/.env`, and restart the backend.

### Port 8000 In Use
```powershell
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

