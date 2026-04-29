# Use an official Node.js runtime as a parent image
FROM node:18-alpine AS builder

# Set the working directory in the container
WORKDIR /app

# Copy the repository (filtered by .dockerignore)
COPY . ./

# Install app dependencies
RUN cd services/indexer && npm install

# Copy the rest of the application code
# (already copied above)

# Copy shared types if necessary (assuming interfaces.ts is self-contained for now)
# COPY services/shared /app/services/shared

# Build the TypeScript code
RUN cd services/indexer && npm run build && ls -la dist/ && echo "Build complete, dist contents listed above"

# --- Production Stage ---
FROM node:18-alpine

WORKDIR /app/services/indexer

# Copy only necessary files from builder stage
COPY --from=builder /app/services/indexer/package*.json ./
# Install production dependencies only
RUN npm install --omit=dev

COPY --from=builder /app/services/indexer/dist ./dist

# Environment variables (can be overridden at runtime)
ENV NODE_ENV=production
ENV BLOCKS_DIR=/data/blocks
ENV REDIS_URL=redis://redis:6379

# Expose the port the app runs on (if it were a server)
# EXPOSE 3000

# Define the command to run your app
CMD ["node", "dist/indexer.js"] 