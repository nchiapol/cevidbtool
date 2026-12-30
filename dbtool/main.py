import io
import os
import tempfile

from flask import (
    Blueprint,
    redirect,
    render_template,
    url_for,
    flash,
    current_app,
    send_file,
)
from flask_login import login_user, login_required, current_user, UserMixin
from flask_wtf import FlaskForm
from flask_wtf.file import FileRequired, FileAllowed
from wtforms import FileField
from oidchelper.exceptions import OIDCAuthError

from .cevidblib.db import CeviDBError
from .cevidblib.filedict import FileFormatError
from .cevidblib.master import Master
from .cevidblib.config import ConfigError, Settings

XLSX_MIMETYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

bp = Blueprint('main', __name__)


class FileForm(FlaskForm):
    """ main form """
    file_ = FileField("Datei", validators=[
        FileRequired(),
        FileAllowed(['xlsx'], "Nur XLSX Dateien erlaubt"),
    ])


class User(UserMixin):
    pass


@bp.route('/login')
def oauth_login():
    return current_app.extensions["oidc"].login()


@bp.route('/oidc/verify')
def handle_callback():
    try:
        claims = current_app.extensions["oidc"].callback()
    except OIDCAuthError as e:
        current_app.logger.warning("login failed: %s", e)
        return render_template('main/denied.html', user=None), 403

    email = str(claims.get("email", "")).strip().lower()
    if email in current_app.config["USER"]:
        user = User()
        user.id = email
        login_user(user)
        return redirect(url_for('main.index'))
    current_app.logger.warning("login denied for %s", email)
    return render_template('main/denied.html', user=email), 403


@bp.route('/', methods=('GET', 'POST'))
@login_required
def index():
    form = FileForm()
    if form.validate_on_submit():
        user_ = current_user.id
        settings_file = current_app.config["USER"][user_]
        with tempfile.TemporaryDirectory(dir=current_app.config["TMP_PATH"]) as tmp:
            fullname = os.path.join(tmp, "data.xlsx")
            form.file_.data.save(fullname)
            try:
                Master(settings=Settings(settings_file)).run(fullname)
                with open(fullname, "rb") as f:
                    result = io.BytesIO(f.read())
            except (CeviDBError, ConfigError, FileFormatError) as e:
                current_app.logger.error("update failed for %s: %s", user_, e)
                flash(f"Error: {e}", "danger")
                return redirect(url_for('main.index'))
            except Exception:  # pylint: disable=broad-except
                current_app.logger.exception("unexpected error for %s", user_)
                flash("Unexpected error, details were written to the server log.",
                      "danger")
                return redirect(url_for('main.index'))
        return send_file(
            result,
            as_attachment=True,
            download_name=os.path.basename(form.file_.data.filename or "") or "update.xlsx",
            mimetype=XLSX_MIMETYPE,
        )
    return render_template('main/page.html', form=form)
