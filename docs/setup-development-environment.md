# Setup a development environment

This guide is primarily aimed at Windows users, but the frontend and backend apps also work on Linux and macOS.

## Prerequisites

- [Git](https://git-scm.com/downloads)
- [Node.js](https://nodejs.org/en/download)
- [Docker](https://docs.docker.com/get-docker/)
- [Python 3.12](https://www.python.org/downloads/release/python-31213/) — use this version specifically, as it matches production
- A [Google Cloud Platform](https://console.cloud.google.com/) account

## Setup

### 1. Clone the repository

Clone using [GitHub Desktop](https://desktop.github.com/) or the command line.

### Backend

### 2. Create a Python virtual environment

```
C:\Python\Python312\python -m venv venv
```

Replace the path with the location of your Python 3.12 installation.

### 3. Activate the virtual environment

Follow the [official guide](https://packaging.python.org/en/latest/guides/installing-using-pip-and-virtual-environments/) and verify the version:

```
python --version
```

### 4. Install dependencies

```
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Configure Google authentication

- Create a new project in [Google Cloud Platform](https://console.cloud.google.com/)
- Go to **Google Auth Platform** and create an app named "Republic of Rome Online"
- Add OAuth scopes: `./auth/userinfo.email`, `./auth/userinfo.profile`, `openid`
- Create a **web application** OAuth client with these redirect URIs:
  - `http://localhost:8000/accounts/google/login/callback/`
  - `http://127.0.0.1:8000/accounts/google/login/callback/`
- Note your **Client ID** and **Client secret**

### 6. Create the backend environment file

Create `.env` in the `backend` folder:

```
ALLOWED_HOSTS=127.0.0.1
DISCORD_INVITE_URL=
DEBUG=True
FRONTEND_ORIGIN=http://127.0.0.1:3000
PARENT_DOMAIN=127.0.0.1
RDS_HOSTNAME=localhost
RDS_NAME=postgres
RDS_PASSWORD=rdspassword
RDS_PORT=5432
RDS_USERNAME=postgres
REDIS_HOSTNAME=127.0.0.1
SECRET_KEY=abc123
SOCIALACCOUNT_GOOGLE_CLIENT_ID=googleclientid
SOCIALACCOUNT_GOOGLE_SECRET=googlesecret
POSTHOG_API_KEY=
```

Replace `googleclientid` with your Google Client ID and `googlesecret` with your Google secret. `RDS_PASSWORD` must match the password the database container is created with in the next step. `POSTHOG_API_KEY` is optional and can be left blank for local development.

### 7. Start PostgreSQL

```
docker run --name ror-postgres -e POSTGRES_PASSWORD=rdspassword -p 5432:5432 -v ror-postgres:/var/lib/postgresql/data --restart unless-stopped -d postgres:16
```

The `ror-postgres` volume keeps the database if the container is removed, and the container starts again whenever Docker does. If PostgreSQL is already installed and using port 5432, stop that service or publish the container on another port (e.g. `-p 5433:5432`) and set `RDS_PORT` to match.

### 8. Initialize the database

```
python manage.py migrate
python manage.py createsuperuser
```

Provide a username and password when prompted.

### 9. Start Redis

```
docker run -p 6379:6379 -d redis:5
```

### 10. Run the backend development server

```
python manage.py runserver
```

Verify it's working at http://127.0.0.1:8000.

### Frontend

### 11. Create the frontend environment file

Create `.env` in the `frontend` folder:

```
BACKEND_URL=http://127.0.0.1:8000/
```

### 12. Install dependencies and start the frontend

```
npm install
npm run dev
```

Access the app at http://localhost:3000 and log in with your superuser credentials.

## Updating an existing environment

### Backend

```
pip install -r requirements.txt
python manage.py migrate
```

### Frontend

```
npm install
```

## IDE

The project includes a VS Code workspace file (`roronline.code-workspace`). Open the project through this file rather than as a folder for the best experience.
