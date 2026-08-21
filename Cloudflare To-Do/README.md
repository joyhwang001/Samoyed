# Samoyed Cloudflare To-Do

This is the always-available Cloudflare Worker version of Samoyed. It exposes:

- the existing mobile UI at `/`;
- authenticated REST endpoints used by the UI;
- a Bearer-authenticated Streamable HTTP MCP endpoint at `/mcp`;
- persistent to-do storage in Cloudflare D1.

The secret `SAMOYED_TO_DO_API_KEY` is intentionally not stored in this folder.

## iPhone Home Screen widget

`public/samoyed-today-widget.js` is a large Scriptable widget that displays the
current day's scheduled items. The script asks for the API key on its first
manual run and stores it in the iPhone Keychain; the key is not embedded in the
downloadable file.
