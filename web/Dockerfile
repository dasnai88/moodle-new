FROM node:22-alpine
WORKDIR /app
ARG NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
COPY package.json package-lock.json /app/
RUN npm ci
COPY . /app
RUN npm run build
CMD ["npm", "run", "start"]
