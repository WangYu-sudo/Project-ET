# -*- coding: utf-8 -*-
"""
启动入口
"""
import os
import sys

# 确保 server 包可被找到
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from server import create_app
from server.extensions import db
from server.models import User, Exam, Student

app = create_app(os.environ.get('FLASK_ENV', 'default'))


@app.cli.command('init-db')
def init_db():
    """初始化数据库（创建表）"""
    with app.app_context():
        db.create_all()
        print('数据库表已创建')


@app.cli.command('create-default-admin')
def create_default_admin():
    """确保有一个默认管理员"""
    with app.app_context():
        if User.query.filter_by(is_admin=True).first():
            print('已存在管理员，跳过')
            return
        admin = User(username='admin', fullname='系统默认管理员',
                     role='admin', is_admin=True)
        admin.set_password('admin')
        db.session.add(admin)
        db.session.commit()
        print('默认管理员已创建：admin / admin')


@app.cli.command('check-exam')
def check_exam():
    """
    检查自动开启的考试 —— 可配合 crontab 或定时调度器
    python manage.py check-exam
    """
    from server.models import Exam
    with app.app_context():
        from datetime import datetime
        now = datetime.now()
        count = 0
        exams = Exam.query.filter_by(auto_start=True, started=False, finished=False).all()
        for exam in exams:
            if exam.start_time <= now:
                exam.started = True
                count += 1
        db.session.commit()
        print(f'已自动开启 {count} 场考试')


@app.cli.command('seed-db')
def seed_db():
    """生成测试数据：1 考试 + 20 学生 + 1 教师 + 1 管理员"""
    import random
    from datetime import datetime, timedelta
    with app.app_context():
        # 管理员
        if not User.query.filter_by(is_admin=True).first():
            admin = User(username='admin', fullname='系统管理员', role='admin', is_admin=True)
            admin.set_password('admin')
            db.session.add(admin)

        # 教师
        if not User.query.filter_by(username='teacher1').first():
            t = User(username='teacher1', fullname='张老师', role='teacher', is_admin=False)
            t.set_password('teacher123')
            db.session.add(t)
            db.session.commit()

        teacher = User.query.filter_by(username='teacher1').first()
        now = datetime.now()

        # 考试
        exam = Exam(
            name='《Python程序设计》期中测试',
            start_time=now - timedelta(minutes=5),
            auto_start=False,
            started=True,
            finished=False,
            created_by_id=teacher.id,
        )
        db.session.add(exam)
        db.session.flush()

        # 20 个学生
        for i in range(1, 21):
            number = f'20210{0:02d}{i:02d}'.format(i)
            student = Student(
                exam_id=exam.id,
                number=number,
                name=f'学生{i:02d}',
                clazz=f'计科{random.choice([1, 2])}班',
            )
            db.session.add(student)

        db.session.commit()
        print('种子数据生成完成')
        print(f'  考试: {exam.name} (id={exam.id})')
        print(f'  管理员: admin / admin')
        print(f'  教师:   teacher1 / teacher123')
        print(f'  学生:   20 人')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    host = '0.0.0.0'
    port = int(os.environ.get('PORT', 5000))
    try:
        # 生产/打包环境用 waitress，多线程支撑几十个学生并发提交
        from waitress import serve
        serve(app, host=host, port=port, threads=8)
    except ImportError:
        # 本地开发环境没装 waitress 时回退到 Flask 自带服务器
        # debug=False 避免 werkzeug reloader fork 导致 APScheduler 启动两份
        app.run(host=host, port=port, debug=False, use_reloader=False)
