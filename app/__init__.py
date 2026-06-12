from flask import Flask, render_template
from app.config import Config
from app.extensions import db, migrate, login_manager, mail, csrf, limiter


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Отключаем кэш шаблонов
    app.jinja_env.auto_reload = True
    app.config['TEMPLATES_AUTO_RELOAD'] = True

    # Инициализация расширений
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # Загрузка пользователя для Flask-Login
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Регистрация blueprints
    from app.auth.routes import auth
    from app.main.routes import main
    from app.cabinet.routes import cabinet
    from app.manager.routes import manager

    print('Blueprints loaded:', auth, main, cabinet, manager)

    app.register_blueprint(auth)
    app.register_blueprint(main)
    app.register_blueprint(cabinet)
    app.register_blueprint(manager)

    print('Registered blueprints:', list(app.blueprints.keys()))

    # Обработчики ошибок
    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template('errors/500.html'), 500

    return app