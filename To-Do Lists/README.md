# Samoyed To-Do List

The Claude integration starts the local FastAPI server and MCP bridge together. Items are stored in `to_do.sqlite3`, and all API endpoints require the key saved in `.to_do_api_key` through the `X-API-Key` header.

## Remote phone access

Remote access uses an opt-in ngrok HTTPS tunnel. The Claude Desktop server configuration already contains these environment variables:

```json
"env": {
  "SAMOYED_ENABLE_REMOTE_ACCESS": "true",
  "NGROK_AUTHTOKEN": ""
}
```

Create an ngrok account, paste its authtoken into the blank value, and restart Claude Desktop. While the value is blank, the integration remains local and continues working normally. Once configured, the public address is written to `.to_do_public_url`. Open `<public-address>/docs` on the phone, use **Authorize** to enter the value from `.to_do_api_key`, and then call the API endpoints.

The computer and Claude integration must remain running. Without a reserved ngrok domain, the public address may change after restarting.

## Remote MCP clients

The same public tunnel exposes a Streamable HTTP MCP endpoint at
`<public-address>/mcp`. It uses Bearer authentication: enter the value saved in
`.to_do_api_key` as the client's bearer token. The existing Claude Desktop
integration continues to use the bridge through stdio.
