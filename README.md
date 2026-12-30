Flask Interface for CeviDB-Tool
===============================

This tool provides a webinterface for the cevidbtool.
Using a webinterface simplifies maintenance and reduces
the support needed for new regions wanting to use the tool.

Setup Debian
------------
  - Install Flask and all dependencies via apt (see `Dockerfile` for the list)
  - install [oidchelper](oidchelper/README.md) separately
  - clone this repo into `/var/www/db2excel_flask`
  - copy `instance/example_config.py` to `instance/config.py` and adjust it
    (`SECRET_KEY` must be a long random value, `OAUTH.provider` the full URL of the CeviDB)
  - add one `instance/<name>.ini` per file type (see `instance/example.ini`)
  - symlink:
    - `/usr/share/javascript/bootstrap4` to `dbtool/static/bootstrap`
    - `/usr/share/javascript/jquery` to `dbtool/static/jquery`
  - setup apache2 vhost `db2excel` with pointing to `/var/www/db2excel_flask/wsgi/db2excel.wsgi`
  - the OIDC client in the CeviDB needs the redirect URI `https://<host>/oidc/verify`
    and the scopes `openid email`
  - API access uses the JSON:API of the CeviDB (`/api/roles`, `/api/people`) with a
    service token or personal access token configured as `api_token` in the `.ini` file

Development
-----------
The app is developed and tested inside the container (current Debian stable):

    OIDCHELPER_PATH=/path/to/oidchelper/ docker-compose up --build
    OIDCHELPER_PATH=/path/to/oidchelper/ docker-compose run --rm flask-app python3 -m unittest discover -s test -t .
