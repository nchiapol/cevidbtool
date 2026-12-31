import os
import glob
import configparser

from flask import Flask

from .cevidblib.config import ConfigError, Settings

PLACEHOLDER_SECRET_KEY = "replace-with-random-value"


def create_app(config = None):
    app = Flask(__name__, instance_relative_config=True)

    if config is None:
        app.config.from_pyfile("config.py")
    else:
        app.config.from_mapping(config)

    secret_key = app.config.get("SECRET_KEY")
    if (
        not secret_key
        or (isinstance(secret_key, str) and not secret_key.strip())
        or secret_key == PLACEHOLDER_SECRET_KEY
    ):
        raise RuntimeError(
            "SECRET_KEY must be set to a random value in instance/config.py"
        )
    if not app.config.get("TESTING") and len(secret_key) < 16:
        app.logger.warning("SECRET_KEY is shorter than 16 characters")


    app.config["USER"] = {}
    for filename in glob.glob(os.path.join(app.instance_path, "*.ini")):
        conf = configparser.ConfigParser()
        conf.read(filename, encoding="utf-8") # !! encoding must be specified
        try:
            users = [u.strip().lower() for u in conf.get("db", "allowed_users").split(",")]
        except (configparser.NoOptionError, configparser.NoSectionError):
            app.logger.warning("Broken config file: %s (ignoring)", filename)
            continue
        try:
            Settings(filename)
        except ConfigError as e:
            app.logger.error("Invalid config: %s (users will see this error)", e)
        for user in users:
            if len(user) == 0:
                continue
            if user in app.config["USER"]:
                app.logger.warning("User %s present in more then one config file. Ignoring %s", user, filename)
                continue
            app.config["USER"][user] = filename


    app.config["TMP_PATH"] = os.path.join(app.instance_path, "tmp")
    try:
        os.makedirs(app.config["TMP_PATH"])
    except FileExistsError:
        pass


    from oidchelper.flask import OIDC
    OIDC(
        app,
        callback="main.handle_callback",
        scope="openid email",
        cache_location=app.instance_path,
    )

    from flask_login import LoginManager
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "main.oauth_login"
    login_manager.login_message = None
    login_manager.login_message_category = "info"

    from . import main
    app.register_blueprint(main.bp)
    app.add_url_rule('/', endpoint='index')

    @login_manager.user_loader
    def load_user(email):  # pylint: disable=unused-variable
        """ Load user-object for logged in user

        `user_id` is stored in the session iff the user
        previously logged in successfully.
        So the user is authenticated automatically
        """
        if email not in app.config["USER"]:
            return

        user = main.User()
        user.id = email
        return user

    return app

