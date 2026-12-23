#!/bin/sh
# Least-privilege login for the MCP server: read everything, append tickets, nothing else.
set -e
psql -v ON_ERROR_STOP=1 -v pw="$MCP_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE helpdesk_mcp LOGIN PASSWORD :'pw';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO helpdesk_mcp;
GRANT INSERT ON tickets TO helpdesk_mcp;
GRANT USAGE ON SEQUENCE tickets_ticket_id_seq TO helpdesk_mcp;
SQL
