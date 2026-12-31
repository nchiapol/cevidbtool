# use debian as base
FROM debian:stable

# add some Metadata
LABEL "description"="image for flask-apps running on debian stable"
LABEL "author"="Nicola Chiapolini"

# update package list and install
RUN apt-get update && apt-get install -qy --no-install-recommends \
  python3-requests \
  python3-flask \
  python3-flaskext.wtf \
  python3-flask-login \
  python3-openpyxl \
  python3-defusedxml \
  python3-cryptography \
  python3-jwt \
  libjs-jquery \
  libjs-bootstrap4 \
  && rm -rf /var/lib/apt/lists/*

# oidchelper is installed separately in production,
# in development it is taken from the mounted repo
WORKDIR /var/www/flask-app

# set command to run
CMD ["/bin/bash"]
