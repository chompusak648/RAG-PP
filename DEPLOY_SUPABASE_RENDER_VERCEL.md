# Deploy: Supabase + Render + Vercel

## 1. Supabase

1. Create a new Supabase project.
2. Open `SQL Editor`.
3. Run the SQL in [init_pgvector.sql](/E:/RAG-PLOY/RAG-Chatbot-Workshop-main/RAG-Chatbot-Workshop-main/infra/init_pgvector.sql).
4. If you want demo SQL data too, run [seed.sql](/E:/RAG-PLOY/RAG-Chatbot-Workshop-main/RAG-Chatbot-Workshop-main/backend/sql/seed.sql).
5. Copy the connection string from `Project Settings -> Database`.

Recommended:
- Use the direct connection string or session pooler string from Supabase.
- Keep SSL enabled. The backend now auto-adds `sslmode=require` for non-local databases.

## 2. Render Backend

Create a new `Web Service` from this repo or upload the project.

Render settings:
- Runtime: `Python`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/health`

Environment variables:
- `GEMINI_API_KEY` = your Gemini API key
- `DATABASE_URL` = your Supabase Postgres connection string
- `DB_SSLMODE` = `require`
- `CORS_ORIGINS` = your Vercel URL, for example `https://your-app.vercel.app`
- `UPLOAD_DIR` = `uploads`
- `EMBED_MODEL` = `gemini-embedding-001`
- `CHAT_MODEL` = `gemini-2.5-flash`
- `EMBED_DIM` = `768`
- `TOP_K` = `5`

If you use Blueprint deploy on Render, [render.yaml](/E:/RAG-PLOY/RAG-Chatbot-Workshop-main/RAG-Chatbot-Workshop-main/render.yaml) is already prepared.

## 3. Vercel Frontend

Create a new Vercel project and set:
- Root Directory: `frontend`
- Framework Preset: `Vite`

Environment variable:
- `VITE_API_BASE_URL` = your Render backend URL, for example `https://your-backend.onrender.com`

Optional for local dev:
- `VITE_DEV_API_PROXY_TARGET` = `http://localhost:8000`

`frontend/vercel.json` is already added for SPA routing.

## 4. Order To Deploy

1. Create Supabase and run SQL.
2. Deploy backend on Render and wait until `/health` returns `ok`.
3. Put the Render backend URL into Vercel as `VITE_API_BASE_URL`.
4. Deploy frontend on Vercel.
5. Update `CORS_ORIGINS` in Render to the final Vercel domain if it changes.

## 5. Important Notes

- Uploaded files are stored in the backend filesystem under `uploads`. On Render this storage is ephemeral unless you attach persistent storage or move files to object storage.
- The hardcoded Gemini API key was removed from the code. Use environment variables only.
- The frontend now reads the API base URL from `VITE_API_BASE_URL`, so it works when frontend and backend are on different domains.
