# Build stage: copy built Flutter web assets
FROM nginx:alpine as production

# Copy custom nginx config
COPY nginx.conf /etc/nginx/nginx.conf
COPY conf.d/ /etc/nginx/conf.d/

# Copy built Flutter web app
COPY frontend/build/web /usr/share/nginx/html

# Create certbot directory for Let's Encrypt
RUN mkdir -p /var/www/certbot

# Expose ports
EXPOSE 80 443

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost/config/health || exit 1

# Start nginx
CMD ["nginx", "-g", "daemon off;"]