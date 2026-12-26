# Putting Navisense online for free

One container on **Render** serves the app. **Neon** holds the PostgreSQL database with PostGIS. Plans change, so check both pricing pages first. Details below were checked in December 2026.

## 1. GitHub

Create an empty repository on GitHub, then in the project folder:

```
git init
git add .
git commit -m "Navisense"
git branch -M main
git remote add origin https://github.com/YOUR-NAME/navisense.git
git push -u origin main
```

`.env` is not uploaded, because `.gitignore` excludes it. If you ran the setup, `database/seed/road_geometry_osm.json` is uploaded, so the online version also has real road shapes.

## 2. Database on Neon

1. Create a project at <https://neon.com> in a region near India, for example Singapore.
2. Copy the connection string. It starts with `postgresql://`. The app enables PostGIS by itself.

## 3. App on Render

1. At <https://render.com> choose **New → Blueprint** and select your repository. Render reads `render.yaml`.
2. Enter `DATABASE_URL` (from Neon) and `FRONTEND_URL` (`https://YOUR-APP.onrender.com`).
3. Wait for the build, then open your address.
4. Put the link in the README, on LinkedIn and in your resume.

## What to know

- Free Render services sleep after 15 minutes without visitors and need about a minute to wake up. **Open your link shortly before an interview.**
- Uploaded photos are lost when a free service restarts. Real use needs a disk or object storage.
- The demo administrator is public. It cannot see real users, real SOS events or exact wildlife places, and it cannot change settings on a production server.
- Run one server process only. Live vehicles are kept in memory.

## For real users

- Set `DEMO_MODE=false` and use a new database, so that no demo accounts exist.
- Create your administrator (see [setup.md](setup.md)) and set up SMTP.
- The free Open-Meteo service is for non-commercial use. A business needs its paid plan.
- The public OpenStreetMap tile server is only for light use. Set another provider with `VITE_MAP_TILE_URL`.
- Confirm every road rule with the authority, and get legal advice about safety warnings and location data.

## Your own server

```
docker compose --profile full up -d --build
```

Put HTTPS in front of port 8080 (for example with Caddy), change the database password, and set `SECRET_KEY` and `ENVIRONMENT=production` in `.env`. GPS works in browsers only over HTTPS.
