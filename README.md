# TGS AI

TGS is a self-hosted AI assistant built with Django, Python, jQuery, and MySQL.
Its first version provides private conversation history, anonymous session isolation,
a responsive chat interface, and a replaceable local language-model provider.

For a detailed explanation of data flow, APIs, third-party dependencies, privacy,
and model training options, read [`docs/TGS_ARCHITECTURE.md`](docs/TGS_ARCHITECTURE.md).

## Technology

- Django and Python for the application and AI orchestration
- MySQL for conversations, messages, users, and sessions
- jQuery, Django templates, HTML, and CSS for the interface
- Ollama for running an open language model locally

## Local setup

1. Create and activate a virtual environment.

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env`, then set the MySQL credentials and a new secret key.

3. Start MySQL and create the database. The included portable runtime uses port
   `3307`; update `.env` when connecting to another MySQL server.

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\start-mysql.ps1
   .\.runtime\mysql-8.4.10-winx64\bin\mysql.exe --port=3307 --user=root -e "CREATE DATABASE tgs_ai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
   ```

4. Apply the database migrations and create an administrator.

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

5. Install Ollama, download the configured model, and start its service.

   ```powershell
   ollama pull llama3.2:3b
   ollama serve
   ```

6. Run TGS. The helper starts both the project MySQL instance and Django.

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\start-tgs.ps1
   ```

Open `http://127.0.0.1:8000/`. Django administration is available at
`http://127.0.0.1:8000/admin/` after creating an administrator.

## Configuration

All private and machine-specific values live in `.env`. The model integration is
isolated in `chat/services.py`, so another self-hosted inference engine can be added
without changing the chat or database layers.
