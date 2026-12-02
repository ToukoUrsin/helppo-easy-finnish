FROM oven/bun:1-slim
WORKDIR /app
COPY server.ts blueprint.txt assistant.txt ./
COPY data ./data
COPY public ./public
ENV PORT=8080
EXPOSE 8080
CMD ["bun", "server.ts"]
