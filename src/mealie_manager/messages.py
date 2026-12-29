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
KEY_BAD_CHARACTERS = "The API key contains characters a key can't have. Paste the key again."
ENTER_MEALIE_URL = "Enter the Mealie URL"
URL_MUST_BE_HTTP = "Enter a URL starting with http:// or https://"
ENTER_API_KEY = "Enter the API key"
NO_CONNECTION_SAVED = "No Mealie connection saved"
CONNECTION_SAVED = "Connection saved"
MEALIE_REMOVED = "Mealie connection removed"
REMOVE_MEALIE_PROMPT = "Remove this Mealie connection?"
REMOVE_PROVIDER_PROMPT = "Remove {name}?"

# LLM providers (F02). The PRD gives the rejection text (from LlmAuthError) and "Valid".
PROVIDER_KEY_ACCEPTED = "Key accepted — choose a model"
NO_CHAT_MODELS = "This {name} key can't use any chat models"
MODEL_NOT_LISTED = "Choose a model from the list"
PROVIDER_SAVED = "Saved"
PROVIDER_REMOVED = "Removed"
PROVIDER_NOT_LINKED = "Not linked"
PROVIDER_KEY_SAVED = "Key saved"
PROVIDER_ALREADY_LINKED = "Remove {name} before linking another provider"

# Plan form (F03). The PRD gives the first; the rest follow its style.
CHOOSE_AT_LEAST_ONE_MEAL = "Choose at least one meal"
DAYS_RANGE = "Must be between 1 and 14"
PEOPLE_RANGE = "Must be between 1 and 12"
INVALID_DATE = "Enter a valid date"
NEXT_DAY_LUNCH_NEEDS_LUNCH = "Next day's lunch needs lunch selected"
CHOOSE_LEFTOVERS = "Choose where leftovers go"
MEALIE_NOT_CONNECTED = "Connect Mealie in Settings first"
NO_RECIPE_SLOT = "No recipe — find more or leave empty"
COST_HINT = "Link an AI provider to plan by cost"
DESCRIBE_FILLED = "Filled in from your description. Check the settings, then make the plan."
DESCRIBE_LEFT_OUT = " Some of it isn't supported yet and was left out."
DESCRIBE_FAILED = "Couldn't read the description. Set the plan up below."
DESCRIBE_HINT = "Link an AI provider to describe a plan in words"
PREFERENCE_LABELS = {
    "lower_calorie": "Lower calorie",
    "higher_protein": "Higher protein",
    "lower_cost": "Lower cost",
}

# Meals already in Mealie that the plan counted (F82).
COUNTED_MEALS = "Counting {count} {noun} already in Mealie: {names}"

# Planning settings (F12). The PRD gives the first; the rest follow its style.
NO_REPEAT_RANGE = "Must be between 0 and 365"
SUGGESTION_COUNT_RANGE = "Must be between 0 and 10"
PLANNING_SAVED = "Planning settings saved"

# Site lists (F08). The PRD names no wording.
INVALID_DOMAIN = "Enter a domain such as bbcgoodfood.com"
INVALID_SITE_RULE = "Choose Always allow or Always deny"
SITE_SAVED = "Site list updated"

# Plan editing (F10). The PRD names no wording; these follow its style.
SWAP_NOT_ALLOWED = "That recipe can't be used in this slot"
NO_SWAP_OPTIONS = "No other recipe is allowed here"

# Web discovery (F02, F06).
AI_DISABLED_NOTICE = "Link an AI provider to find recipes on the web"
MODEL_NOTICE = "Choose a model for {name} in Settings to find recipes on the web"

# AI classification (N2). The PRD gives the wording.
CLASSIFY_FAILED = "Couldn't classify some recipes with {name}; they can fill any meal for now."
CLASSIFY_INGREDIENTS_FAILED = (
    "Couldn't sort some ingredients with {name}; shared ingredients may be missed for now."
)

# The plan-run overlay (PRD 005 N1). Its labels live in partials/run_overlay.html.
RUN_FAILED = "Something went wrong"

# Approving and denying suggestions (F07). The PRD names no wording; these follow its style.
SUGGESTION_IMPORTED_PLACED = "Imported {title} and added it to {slot}"
SUGGESTION_IMPORTED_SLOT_CHANGED = (
    "Imported {title}, but {slot} has changed. Pick it from the slot's options"
)
SUGGESTION_IMPORTED_REPEAT = (
    "Imported {title}, but it can't go in {slot} without breaking the no-repeat rule. "
    "Pick it from another slot's options"
)
SUGGESTION_IMPORTED_UNPLACED = "Imported {title}. Pick it from a slot's options"
SUGGESTION_IMPORTED_NOT_PLACED = "Imported {title}, but it could not be placed: {error}"
SUGGESTION_NOT_PARSED = "; its ingredients weren't parsed"  # added to a post-import message
SUGGESTION_IMPORT_FAILED = "Could not import {title}: {error}"
SUGGESTION_READBACK_FAILED = (
    "Imported {title}, but couldn't read it back from Mealie: {error}. Approve again to finish"
)
SUGGESTION_ALREADY_APPROVED = "Already imported"
SUGGESTION_ALREADY_DENIED = "Already denied"
SUGGESTION_DENIED = "Denied {title}. It will not be suggested again"
SUGGESTION_DENIED_BLOCKED = "Denied {title} and blocked {site}"
SUGGESTION_DENY_AFTER_IMPORT = "Already imported, so it can't be denied"
DISCOVERY_NOTHING_NEW = "No new recipes found"
DISCOVERY_SHORTFALL = "Found {found} of {target} web recipes"
DENIED_URLS_NONE = "No denied URLs"
DENIED_URLS_COUNT = "{count} denied {noun}"
DENIED_URLS_CLEARED = "Cleared {count} denied {noun}"

# Save to Mealie (F10). The PRD names no wording; these follow its style.
ALREADY_SAVED_WARNING = (
    "This plan was already saved. Saving again writes only entries that failed or changed."
)
SAVE_NOTHING_TO_DO = "Nothing to save — the plan has no recipes"
SAVE_NOTHING_NEW = "Nothing new to save — every entry is already in Mealie"
SAVE_IN_PROGRESS = "Save already running"
SAVE_REMOVED = "Removed {removed} earlier {noun} from Mealie"
SAVE_RESULT_SAVED = "Saved"
SAVE_RESULT_FAILED = "Failed — {error}"
SAVE_SUMMARY = "Saved {saved} of {total} entries"
SAVE_SUMMARY_FAILED = " — {failed} failed"
SAVE_LIST_CREATED = "Shopping list: {name}"
SAVE_LIST_FAILED = "Shopping list failed — {error}"
