# create a copy of this file as `config.py`
# and adjust the values
# must be a long random value (e.g. `python3 -c "import secrets; print(secrets.token_hex(32))"`)
SECRET_KEY='replace-with-random-value'

OAUTH = {
        # base url of the OIDC provider (the CeviDB)
        "provider": "https://cevi.puzzle.ch",
        "id": "replace-with-id",
        "secret": "replace-with-secret",
        }
