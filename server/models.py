# -*- coding: utf-8 -*-
"""
数据模型定义
参考开发文档 5.2 节
"""
from datetime import datetime
from .extensions import db


# ==================== 用户 ====================
class User(db.Model):
    """教师/管理员用户（非 Django 内置，自建简化版）"""
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    fullname = db.Column(db.String(50), nullable=False, default='')
    role = db.Column(db.String(20), nullable=False, default='teacher')  # admin / teacher
    is_admin = db.Column(db.Boolean, nullable=False, default=False)      # 是否管理员
    created_at = db.Column(db.DateTime, default=datetime.now)

    # 反向关系
    exams = db.relationship('Exam', backref='created_by', lazy='dynamic')

    def set_password(self, password, bcrypt_instance=None):
        if bcrypt_instance is not None:
            self.password_hash = bcrypt_instance.generate_password_hash(password).decode('utf-8')
        else:
            # 避免循环引用
            from .extensions import bcrypt
            self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password, bcrypt_instance=None):
        if bcrypt_instance is not None:
            return bcrypt_instance.check_password_hash(self.password_hash, password)
        from .extensions import bcrypt
        return bcrypt.check_password_hash(self.password_hash, password)

    @property
    def is_authenticated(self):
        return True

    @property
    def is_active(self):
        return True

    def get_id(self):
        return str(self.id)

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


# ==================== 考试 ====================
class Exam(db.Model):
    """考试"""
    __tablename__ = 'exam'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    auto_start = db.Column(db.Boolean, nullable=False, default=True)
    started = db.Column(db.Boolean, nullable=False, default=False)
    finished = db.Column(db.Boolean, nullable=False, default=False)
    archived = db.Column(db.Boolean, nullable=False, default=False)
    cleaned = db.Column(db.Boolean, nullable=False, default=False)
    paper = db.Column(db.String(200), nullable=True)            # 试卷文件相对路径
    downloaded = db.Column(db.Boolean, nullable=False, default=False)  # 是否已打包下载答卷（清理前必为 True）
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    students = db.relationship('Student', backref='exam', lazy='dynamic',
                               cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='exam', lazy='dynamic',
                                     cascade='all, delete-orphan')

    @property
    def status_text(self):
        if self.cleaned:
            return '已清理'
        if self.finished:
            return '已结束'
        if self.started:
            return '进行中'
        return '未开始'

    @property
    def paper_exists(self):
        import os
        return bool(self.paper) and os.path.exists(self.paper)

    def __repr__(self):
        return f'<Exam {self.name}>'


# ==================== 学生 ====================
class Student(db.Model):
    """考试中的学生名单"""
    __tablename__ = 'student'
    __table_args__ = (
        db.UniqueConstraint('exam_id', 'number', name='uq_exam_student_number'),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False, index=True)
    number = db.Column(db.String(30), nullable=False, index=True)   # 学号
    name = db.Column(db.String(50), nullable=False)                # 姓名
    clazz = db.Column(db.String(50), nullable=False, default='')    # 班级

    binding = db.relationship('Binding', backref='student', uselist=False,
                              cascade='all, delete-orphan')
    submits = db.relationship('Submit', backref='student', lazy='dynamic',
                              cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Student {self.number} {self.name}>'


# ==================== IP 绑定 ====================
class Binding(db.Model):
    """IP 绑定：一个学生只能有一个绑定，一个 IP 也只能绑定一个学生"""
    __tablename__ = 'binding'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'),
                           nullable=False, unique=True, index=True)
    ip = db.Column(db.String(50), nullable=False, index=True)
    login_time = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Binding student={self.student_id} ip={self.ip}>'


# ==================== 提交 ====================
class Submit(db.Model):
    """答案提交记录：每次上传新增一条，也可只保留最后一次"""
    __tablename__ = 'submit'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'),
                           nullable=False, index=True)
    file_path = db.Column(db.String(200), nullable=False)   # 相对路径
    filename = db.Column(db.String(200), nullable=False)     # 原始文件名
    submit_time = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f'<Submit {self.filename}>'


# ==================== 通知 ====================
class Notification(db.Model):
    """考试通知"""
    __tablename__ = 'notification'

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    __table_args__ = (
        db.Index('idx_notification_exam_created', 'exam_id', 'created_at'),
    )

    def __repr__(self):
        return f'<Notification exam={self.exam_id}>'


# ==================== 系统配置 ====================
class ConfigItem(db.Model):
    """键值对形式的系统配置"""
    __tablename__ = 'config'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False, index=True)
    value = db.Column(db.String(500), nullable=False, default='')

    @classmethod
    def get(cls, key, default=''):
        item = cls.query.filter_by(key=key).first()
        return item.value if item else default

    @classmethod
    def set(cls, key, value):
        item = cls.query.filter_by(key=key).first()
        if item:
            item.value = value
        else:
            item = cls(key=key, value=value)
            db.session.add(item)
        db.session.commit()
        return item

    def __repr__(self):
        return f'<Config {self.key}={self.value}>'
