# -*- coding: utf-8 -*-
"""
认证业务逻辑：选择角色登录、管理员登录、教师登录、学生登录、退出
"""
from flask import render_template, redirect, url_for, flash, session as flask_session

from ..extensions import db, bcrypt
from ..models import User, Exam, Student, Binding
from ..utils import get_client_ip, exam_is_available


def index():
    """首页：选择角色登录"""
    return render_template('login.html', role='select')


# ==================== 管理员登录 ====================
def admin_login(flask_request):
    if flask_request.method == 'POST':
        username = flask_request.form.get('username', '').strip()
        password = flask_request.form.get('password', '')

        # 默认 admin/admin —— 仅当数据库无管理员时可用
        has_admin = User.query.filter_by(is_admin=True).first() is not None
        if not has_admin and username == 'admin' and password == 'admin':
            # 自动创建默认管理员
            user = User(username='admin', fullname='系统默认管理员', role='admin', is_admin=True)
            user.set_password('admin')
            db.session.add(user)
            db.session.commit()
            return _login_success_common(user, flask_request, login_role='admin')

        user = User.query.filter_by(username=username).first()
        if user and user.is_admin and user.check_password(password):
            return _login_success_common(user, flask_request, login_role='admin')

        flash('账号或密码错误', 'danger')
        return render_template('login.html', role='admin')

    return render_template('login.html', role='admin')


# ==================== 教师登录 ====================
def teacher_login(flask_request):
    if flask_request.method == 'POST':
        username = flask_request.form.get('username', '').strip()
        password = flask_request.form.get('password', '')

        user = User.query.filter_by(username=username).first()
        # 从教师入口进：只要 role 是 teacher 就允许（即便同时有管理员权限 is_admin=True）
        if user and user.role == 'teacher' and user.check_password(password):
            return _login_success_common(user, flask_request, login_role='teacher')

        flash('教师账号或密码错误', 'danger')
        return render_template('login.html', role='teacher')

    return render_template('login.html', role='teacher')


def _login_success_common(user, flask_request, login_role):
    """login_role: 'admin' 或 'teacher'，由入口函数传入，决定 session role 和跳哪一侧"""
    flask_session.clear()
    flask_session['user_id'] = user.id
    flask_session['username'] = user.username
    flask_session['fullname'] = user.fullname
    flask_session['role'] = login_role

    next_url = flask_request.args.get('next') or flask_request.form.get('next')
    if next_url:
        return redirect(next_url)
    if login_role == 'admin':
        return redirect(url_for('admin.teacher_list'))
    return redirect(url_for('teacher.exam_list'))


# ==================== 学生登录 ====================
def student_login(flask_request):
    if flask_request.method == 'POST':
        number = flask_request.form.get('number', '').strip()
        name = flask_request.form.get('name', '').strip()
        ip = get_client_ip()

        # 找一场可用的考试
        # 按 start_time 倒序，取"最新一场"进行中的考试
        exam = (Exam.query.filter(Exam.started.is_(True),
                                  Exam.finished.is_(False),
                                  Exam.cleaned.is_(False))
                           .order_by(Exam.start_time.desc(), Exam.id.desc())
                           .first())
        if not exam:
            flash('当前没有正在进行的考试', 'warning')
            return render_template('login.html', role='student')

        student = Student.query.filter_by(exam_id=exam.id, number=number, name=name).first()
        if not student:
            flash('学生信息不存在，请确认学号和姓名', 'danger')
            return render_template('login.html', role='student')

        # 检查 IP 绑定
        if Binding.query.filter_by(student_id=student.id).first():
            flash('该学生已在其他电脑登录', 'danger')
            return render_template('login.html', role='student')

        if Binding.query.filter_by(ip=ip).first():
            flash('这台电脑已登录其他学生', 'danger')
            return render_template('login.html', role='student')

        # 绑定
        binding = Binding(student_id=student.id, ip=ip)
        db.session.add(binding)
        db.session.commit()

        flask_session.clear()
        flask_session['student_id'] = student.id
        flask_session['student_number'] = student.number
        flask_session['student_name'] = student.name
        flask_session['exam_id'] = exam.id
        flask_session['ip'] = ip

        return redirect(url_for('student.exam_page'))

    return render_template('login.html', role='student')


# ==================== 退出 ====================
def logout():
    # 如果是学生，尝试解除绑定（可选）
    student_id = flask_session.get('student_id')
    if student_id:
        Binding.query.filter_by(student_id=student_id).delete()
        db.session.commit()
    flask_session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('auth.index'))
