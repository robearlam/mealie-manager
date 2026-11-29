"""User-facing message strings."""
# ruff: noqa: S105 - these are UI messages that mention passwords, not credentials

SET_PASSWORD_HEADING = "Set admin password"
PASSWORD_REQUIRED = "Enter a password"
PASSWORDS_DONT_MATCH = "Passwords don't match"
INCORRECT_PASSWORD = "Incorrect password"

# Mealie connection (F01). Failure texts for Mealie errors live on the client's exceptions.
MEALIE_CONNECTED = "Connected — Mealie {version}, {count} {noun}"
MEALIE_SAVED_SUFFIX = ". Saved."
STORED_KEY_UNREADABLE = "Stored key can't be read (secret key changed) — enter it again"
ENTER_MEALIE_URL = "Enter the Mealie URL"
URL_MUST_BE_HTTP = "Enter a URL starting with http:// or https://"
ENTER_API_KEY = "Enter the API key"
NO_CONNECTION_SAVED = "No Mealie connection saved"
CONNECTION_SAVED = "Connection saved"
