const path = require('path');
/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Output standalone build for Docker deployment
  output: 'standalone',
  webpack(config) {
    config.resolve.alias['@'] = path.resolve(__dirname, 'src');
    return config;
  },
  // Optional: configure base path if deploying under a sub-path
  // basePath: '/dashboard',
}

module.exports = nextConfig 