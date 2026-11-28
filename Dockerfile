FROM node:22-slim AS build
WORKDIR /app/client
COPY client/package.json client/package-lock.json ./
RUN npm ci
COPY client/ ./
RUN npx tsc

FROM python:3.13-slim
RUN pip install --no-cache-dir websockets==17.4
WORKDIR /app
COPY server/ server/
COPY --from=build /app/client/index.html /app/client/kebab.jpg client/
COPY --from=build /app/client/dist/ client/dist/
EXPOSE 8765
CMD ["python", "server/server.py"]
