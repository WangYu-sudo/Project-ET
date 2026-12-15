# -*- coding: utf-8 -*-
"""
全局配置文件
"""
import os
import sys


def get_app_dir():
    """
    取应用运行根目录。
    - PyInstaller --onedir 打包后：sys.frozen=True，sys.executable 在 dist/exam/exam.exe
      此时 __file__ 是临时解压目录（sys._MEIPASS），但我们要的是 exe 所在目录
      （因为 media/logs 要可写，必须放在 exe 旁边）
    - 开发模式下：就是 config.py 所在目录
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.dirname(__file__))


BASE_DIR = get_app_dir()


class Config:
    """基础配置"""
    # SECRET_KEY，生产环境务必替换
    SECRET_KEY = os.environ.get('SECRET_KEY', 'please-change-this-secret-key-in-production')

    # 数据库：生产默认 MySQL，TestingConfig 使用 SQLite 内存库
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL',
        'mysql+pymysql://exam:123456@localhost:3306/exam?charset=utf8mb4')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
    }

    # 文件上传
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_CONTENT_LENGTH', 500 * 1024 * 1024))  # 500MB
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'media')
    PAPER_FOLDER = os.path.join(UPLOAD_FOLDER, 'papers')
    SUBMIT_FOLDER = os.path.join(UPLOAD_FOLDER, 'submits')
    TMP_FOLDER = os.path.join(UPLOAD_FOLDER, 'tmp')

    # 分页
    PAGE_SIZE = int(os.environ.get('PAGE_SIZE', 20))

    # 手动开启时间偏差（分钟）
    MANUAL_START_TOLERANCE_MIN = int(os.environ.get('MANUAL_START_TOLERANCE_MIN', 15))

    # 定时任务检查周期（秒）
    SCHEDULER_INTERVAL_SEC = int(os.environ.get('SCHEDULER_INTERVAL_SEC', 60))

    # 默认管理员账号（仅当数据库中无管理员教师时生效）
    DEFAULT_ADMIN_USERNAME = os.environ.get('DEFAULT_ADMIN_USERNAME', 'admin')
    DEFAULT_ADMIN_PASSWORD = os.environ.get('DEFAULT_ADMIN_PASSWORD', 'admin')

    # Session
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = 3600 * 12  # 12小时

    # Session Cookie 安全
    SESSION_COOKIE_HTTPONLY = True        # 防 XSS 窃取
    SESSION_COOKIE_SAMESITE = 'Lax'       # 防 CSRF
    SESSION_COOKIE_SECURE = False         # 本地开发 False，生产 HTTPS 时 True
    WTF_CSRF_TIME_LIMIT = None            # Flask-WTF 默认无过期（如果装了）

    @staticmethod
    def init_app(app):
        for folder in [Config.UPLOAD_FOLDER, Config.PAPER_FOLDER,
                        Config.SUBMIT_FOLDER, Config.TMP_FOLDER]:
            if not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    # 局域网 HTTP 部署（白板机 + 学生机）时必须为 False，
    # 否则浏览器不会回传 Cookie，表现为登录后又跳回登录页
    SESSION_COOKIE_SECURE = False


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}
