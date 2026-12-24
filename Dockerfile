FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
COPY package.json start.mjs ./
COPY src/hosting.mjs ./src/

ENV HOST=0.0.0.0
ENV PORT=8080

EXPOSE 8080
CMD ["node", "start.mjs"]
