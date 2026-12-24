FROM node:22-bookworm-slim AS build

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
COPY frontend/public ./public
RUN npm run build

FROM nginx:1.28-alpine AS frontend

ENV BACKEND_ORIGIN=http://backend:8000
COPY --from=build /app/dist/ /usr/share/nginx/html/
COPY frontend/default.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 8080
