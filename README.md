# NexusAI

An explainable AI investigation assistant. It reads CCTV video, photos and witness statements, describes what it finds ("person in a blue hoodie"), links evidence with reasons, and builds a timeline. It never identifies or accuses anyone.

Status: foundation done (database, server, website, front door, automatic checks). AI models are next.

## What you need installed

Docker Desktop, Git, uv, Node 22 or newer.

## First-time setup

1. Copy the settings template and fill in the values:

        cp .env.example .env

   Names to fill in: POSTGRES_PASSWORD, DJANGO_SECRET_KEY, DJANGO_DEBUG (true on your own machine), DATABASE_URL (postgres://nexus:YOUR_PASSWORD@localhost:5433/nexus).

2. Install the server packages:

        cd server
        uv sync

3. Install the website packages:

        cd client
        npm install

## Start everything

Open three Terminal windows, from the project folder.

1. Database, Redis and the Nginx front door:

        docker compose up -d

2. Server:

        cd server
        uv run python src/manage.py runserver

3. Website:

        cd client
        npm run dev

Then open http://localhost:8080 (the website) and http://localhost:8080/api/health (should show status ok and database connected).

## Ports

| Port | What |
|---|---|
| 8080 | Nginx front door, use this one |
| 5173 | Website (Vite) behind Nginx |
| 8000 | Server (Django) behind Nginx |
| 5433 | PostgreSQL (5433 because 5432 is often used by a database already on the Mac) |
| 6379 | Redis |

## Folders

- server/ : Django API
- client/ : React website
- ml/ : AI models, training and evaluation
- shared/ : taxonomy.json, the shared vocabulary for colours, objects and clothing
- nginx/ : front door settings
- docs/ : decisions and notes

## Rules

- Never commit .env, datasets, videos, model weights or signed consent forms.
- The system only describes. It never names or accuses a person.
- Do not run database migrations until the custom User model exists.

## Licence

AGPL-3.0, see LICENSE.
