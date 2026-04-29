# Dockerfile for Next.js App (metrics-dashboard)

# 1. Install dependencies only when needed
FROM node:18-alpine AS deps
# Check https://github.com/nodejs/docker-node/tree/b4117f9333da4138b03a546ec926ef50a31506c3#nodealpine to understand why libc6-compat might be needed.
RUN apk add --no-cache libc6-compat
WORKDIR /app/services/metrics-dashboard

# Install dependencies based on the preferred package manager
COPY package.json package-lock.json* ./ 
# Omit dev dependencies for production build stage
RUN npm install --omit=dev 

# 2. Rebuild the source code only when needed
FROM node:18-alpine AS builder
WORKDIR /app/services/metrics-dashboard
COPY --from=deps /app/services/metrics-dashboard/node_modules ./node_modules
COPY . ./ 

# Next.js collects completely anonymous telemetry data about general usage.
# Learn more here: https://nextjs.org/telemetry
# Uncomment the following line in case you want to disable telemetry during the build.
# ENV NEXT_TELEMETRY_DISABLED 1

RUN npm run build

# 3. Production image, copy all the files and run next
FROM node:18-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
# Uncomment the following line in case you want to disable telemetry during runtime.
# ENV NEXT_TELEMETRY_DISABLED 1

RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

# Copy the standalone build output
COPY --from=builder --chown=nextjs:nodejs /app/services/metrics-dashboard/.next/standalone ./services/metrics-dashboard/
# Copy the static assets 
COPY --from=builder --chown=nextjs:nodejs /app/services/metrics-dashboard/.next/static ./services/metrics-dashboard/.next/static
# Copy public assets if any (adjust path if needed)
# COPY --from=builder --chown=nextjs:nodejs /app/services/metrics-dashboard/public ./services/metrics-dashboard/public

# Set the correct user
USER nextjs

# Define the port the app will run on
EXPOSE 3000
ENV PORT=3000

# Define the path to the results file (read by the app)
ENV RESULTS_CSV_PATH=/results/baseline_pnl.csv 

# Server.js is created by the standalone build
CMD ["node", "services/metrics-dashboard/server.js"] 