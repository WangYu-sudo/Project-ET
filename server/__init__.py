# -*- coding: utf-8 -*-
"""
Flask 应用工厂
"""
import os
import sys
from flask import Flask, render_template, request, session as flask_session

from config import config, get_app_dir
from .extensions import db, bcrypt


def _get_pkg_dir():
    """模板/静态资源所在目录。
    frozen 模式下是 sys._MEIPASS（PyInstaller 解压临时目录），
    开发模式下是 server/ 包目录。
    """
    if getattr(sys, 'frozen', False):
        return getattr(sys, '_MEIPASS', get_app_dir())
    return os.path.abspath(os.path.dirname(__file__))


def create_app(config_name=None):
    pkg_dir = _get_pkg_dir()
    frozen = getattr(sys, 'frozen', False)
    # frozen 模式：
    #   --add-data "server\templates;server\templates" → pkg_dir/server/templates
    #   --add-data "static;static"                     → pkg_dir/static
    # 开发模式：
    #   pkg_dir = server/ 包目录，templates 在同级 templates/
    #   static 在 Server/static/（pkg_dir/../static）
    if frozen:
        template_dir = os.path.join(pkg_dir, 'server', 'templates')
        static_dir = os.path.join(pkg_dir, 'static')
    else:
        template_dir = os.path.join(pkg_dir, 'templates')
        static_dir = os.path.join(pkg_dir, '..', 'static')

    app = Flask(__name__,
                template_folder=template_dir,
                static_folder=static_dir,
                static_url_path='/static')

    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'default')
    app.config.from_object(config[config_name])
    # 注入项目根目录（可写目录：media, logs）
    app.config.setdefault('BASE_DIR', get_app_dir())
    config[config_name].init_app(app)

    # 初始化扩展
    from .extensions import init_extensions
    init_extensions(app)

    # 注册蓝图
    register_blueprints(app)

    # 日志初始化
    init_logging(app)

    # 错误页面
    register_error_handlers(app)

    # 动态配置钩子：让 DB 中的 max_upload_mb 每次请求时覆盖 Flask 的 MAX_CONTENT_LENGTH
    init_dynamic_config(app)

    # 调度器初始化
    init_scheduler(app)

    # Shell 上下文
    @app.shell_context_processor
    def make_shell_context():
        return {
            'db': db,
            'bcrypt': bcrypt,
        }

    return app


def register_blueprints(app):
    from .blueprints.auth import auth_bp
    from .blueprints.admin import admin_bp
    from .blueprints.teacher import teacher_bp
    from .blueprints.student import student_bp

    app.register_blueprint(auth_bp)       # /
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(teacher_bp, url_prefix='/teacher')
    app.register_blueprint(student_bp, url_prefix='/student')


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return render_template('error.html', code=404, msg='页面不存在'), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('error.html', code=403, msg='没有权限访问'), 403

    @app.errorhandler(500)
    def server_error(e):
        return render_template('error.html', code=500, msg='服务器内部错误'), 500


def init_logging(app):
    """文件日志 + 控制台日志 + 请求访问日志"""
    import logging
    from logging.handlers import RotatingFileHandler
    import os as _os

    _log_dir = _os.path.join(app.config['BASE_DIR'], 'logs')
    _os.makedirs(_log_dir, exist_ok=True)

    # 根 logger
    app.logger.setLevel(logging.INFO)

    # RotatingFileHandler：单个 5MB，保留 5 个
    _file_handler = RotatingFileHandler(
        _os.path.join(_log_dir, 'app.log'),
        maxBytes=5 * 1024 * 1024, backupCount=5, encoding='utf-8'
    )
    _file_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
    ))
    app.logger.addHandler(_file_handler)

    # 请求访问日志（after_request hook）
    @app.after_request
    def _log_request(response):
        ip = request.headers.get('X-Forwarded-For', request.remote_addr or '-')
        user = flask_session.get('username') or flask_session.get('student_name') or '-'
        app.logger.info(f'{ip} {user} {request.method} {request.path} -> {response.status_code}')
        return response


def init_scheduler(app):
    """启动 APScheduler 后台线程自动开启考试（仅单进程场景）。
    调度间隔优先从数据库 ConfigItem(scheduler_interval_sec) 读取，
    并暴露 reschedule_interval() 供系统配置页热更新调用。
    """
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.interval import IntervalTrigger

        scheduler = BackgroundScheduler(daemon=True)
        # 挂到 app.extensions，让别处可以拿到实例调用 reschedule
        app.extensions['scheduler'] = scheduler

        def _read_interval_sec():
            """优先从 DB 读 scheduler_interval_sec，失败则回退 app.config"""
            with app.app_context():
                try:
                    from .models import ConfigItem
                    raw = ConfigItem.get('scheduler_interval_sec', '')
                    if raw:
                        val = int(raw)
                        if val > 0:
                            return val
                except Exception:
                    pass
            return app.config.get('SCHEDULER_INTERVAL_SEC', 60)

        def _tick():
            with app.app_context():
                from datetime import datetime as _dt
                from .models import Exam
                from .extensions import db as _db
                now = _dt.now()
                count = Exam.query.filter(
                    Exam.auto_start.is_(True),
                    Exam.started.is_(False),
                    Exam.finished.is_(False),
                    Exam.start_time <= now,
                ).update({'started': True})
                if count:
                    _db.session.commit()
                    app.logger.info(f'[APScheduler] 自动开启 {count} 场考试')

        def reschedule_interval():
            """热更新调度间隔：读取最新 DB 值并 reschedule 该 job"""
            current = scheduler.get_job('auto_start_exam')
            if current is None:
                return
            interval = _read_interval_sec()
            scheduler.reschedule_job(
                'auto_start_exam',
                trigger=IntervalTrigger(seconds=interval),
            )
            app.logger.info(f'[APScheduler] 调度间隔已更新为 {interval} 秒')

        # 给 app 也挂一个便捷入口，方便 admin_service 调用
        app.reschedule_scheduler = reschedule_interval

        initial_interval = _read_interval_sec()
        scheduler.add_job(
            _tick, IntervalTrigger(seconds=initial_interval),
            id='auto_start_exam', replace_existing=True
        )
        scheduler.start()
        app.logger.info(f'[APScheduler] 后台调度器已启动，间隔 {initial_interval} 秒')
    except ImportError:
        app.logger.warning('[APScheduler] 未安装，后台自动开启不可用。'
                           'pip install APScheduler>=3.10 或使用 crontab: python run.py check-exam')


def init_dynamic_config(app):
    """把数据库 ConfigItem 中的动态配置项挂到请求前钩子：
    - max_upload_mb → 覆盖 Flask 的 MAX_CONTENT_LENGTH（Werkzeug 会据此在请求体超限时抛 413）
    """

    @app.before_request
    def _apply_db_max_upload():
        try:
            from .models import ConfigItem
            raw = ConfigItem.get('max_upload_mb', '')
            if raw:
                mb = int(raw)
                if mb > 0:
                    app.config['MAX_CONTENT_LENGTH'] = mb * 1024 * 1024
        except Exception:
            # 读不到 / 非法值就保持 config.py 里的默认 500MB
            pass
