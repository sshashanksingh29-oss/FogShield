FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY render_demo/App.jsx ./src/App.jsx
COPY render_demo/prepare.mjs ./
ENV VITE_API_BASE_URL=/api
RUN node prepare.mjs && npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY sam/function/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt boto3 fastapi uvicorn "pillow>=12,<15"
COPY sam/function/src ./src
COPY render_demo/server.py render_demo/community.py ./
COPY --from=ui /ui/dist ./dist
USER 10001
EXPOSE 10000
CMD ["sh","-c","exec uvicorn server:app --host 0.0.0.0 --port ${PORT:-10000}"]
