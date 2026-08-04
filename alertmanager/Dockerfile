FROM prom/alertmanager:v0.27.0

# Copy template
COPY alertmanager.yml.template /etc/alertmanager/alertmanager.yml.template

# Copy entrypoint
COPY entrypoint.sh /entrypoint.sh

# Temporarily switch to root to set permissions, then restore default user
USER root
RUN ["chmod", "+x", "/entrypoint.sh"]
USER nobody

ENTRYPOINT ["/entrypoint.sh"]
CMD []
