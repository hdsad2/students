#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网页版学生管理系统 - 单文件完整版
技术栈：Flask + SQLite3 + 原生HTML/CSS/JS
作者：Python全栈开发者
版本：1.0.0
"""

import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify

# 初始化Flask应用
app = Flask(__name__)
app.secret_key = 'student_management_system_secret_key_2025'
app.config['DATABASE'] = 'student_management.db'

# 数据库连接函数
def get_db():
    """获取数据库连接"""
    db = sqlite3.connect(app.config['DATABASE'])
    db.row_factory = sqlite3.Row
    return db

def init_db():
    """初始化数据库，创建所有需要的表"""
    db = get_db()
    cursor = db.cursor()
    
    # 创建班级表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 创建学生表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            gender TEXT NOT NULL,
            age INTEGER NOT NULL,
            class_id INTEGER NOT NULL,
            phone TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (class_id) REFERENCES classes (id)
        )
    ''')
    
    # 创建成绩表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            chinese INTEGER NOT NULL CHECK (chinese >= 0 AND chinese <= 100),
            math INTEGER NOT NULL CHECK (math >= 0 AND math <= 100),
            english INTEGER NOT NULL CHECK (english >= 0 AND english <= 100),
            total INTEGER GENERATED ALWAYS AS (chinese + math + english) VIRTUAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students (student_id) ON DELETE CASCADE
        )
    ''')
    
    # 创建用户表（用于登录）
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 插入默认管理员账户
    cursor.execute('SELECT * FROM users WHERE username = ?', ('admin',))
    if not cursor.fetchone():
        cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', 
                      ('admin', '123456'))
    
    db.commit()
    db.close()

# 登录验证装饰器
def login_required(f):
    """登录验证装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            flash('请先登录系统', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# 路由定义开始
@app.route('/')
def index():
    """首页重定向到登录页"""
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """登录页面"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            flash('用户名和密码不能为空', 'error')
            return render_template('login.html')
        
        db = get_db()
        cursor = db.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ? AND password = ?', 
                      (username, password))
        user = cursor.fetchone()
        db.close()
        
        if user:
            session['logged_in'] = True
            session['username'] = username
            flash('登录成功！', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('用户名或密码错误', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """退出登录"""
    session.clear()
    flash('已成功退出登录', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    """系统仪表盘"""
    db = get_db()
    cursor = db.cursor()
    
    # 获取统计数据
    cursor.execute('SELECT COUNT(*) as total FROM students')
    total_students = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM classes')
    total_classes = cursor.fetchone()['total']
    
    # 获取各班级人数
    cursor.execute('''
        SELECT c.class_name, COUNT(s.id) as student_count
        FROM classes c
        LEFT JOIN students s ON c.id = s.class_id
        GROUP BY c.id
        ORDER BY c.class_name
    ''')
    class_stats = cursor.fetchall()
    
    # 获取成绩统计
    cursor.execute('''
        SELECT 
            COUNT(*) as total_scores,
            AVG(chinese) as avg_chinese,
            AVG(math) as avg_math,
            AVG(english) as avg_english,
            AVG(total) as avg_total,
            SUM(CASE WHEN chinese >= 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as chinese_pass_rate,
            SUM(CASE WHEN math >= 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as math_pass_rate,
            SUM(CASE WHEN english >= 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as english_pass_rate
        FROM scores
    ''')
    score_stats = cursor.fetchone()
    
    db.close()
    
    return render_template('dashboard.html',
                          total_students=total_students,
                          total_classes=total_classes,
                          class_stats=class_stats,
                          score_stats=score_stats)

# 学生管理相关路由
@app.route('/students')
@login_required
def student_list():
    """学生列表页面"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '').strip()
    class_filter = request.args.get('class', '')
    
    db = get_db()
    cursor = db.cursor()
    
    # 构建查询条件
    query = '''
        SELECT s.*, c.class_name 
        FROM students s 
        JOIN classes c ON s.class_id = c.id
        WHERE 1=1
    '''
    params = []
    
    if search:
        query += ' AND (s.student_id LIKE ? OR s.name LIKE ? OR s.phone LIKE ?)'
        search_param = f'%{search}%'
        params.extend([search_param, search_param, search_param])
    
    if class_filter:
        query += ' AND c.class_name = ?'
        params.append(class_filter)
    
    query += ' ORDER BY s.created_at DESC'
    
    # 分页
    per_page = 10
    offset = (page - 1) * per_page
    
    # 获取总记录数
    count_query = query.replace('SELECT s.*, c.class_name', 'SELECT COUNT(*) as total')
    cursor.execute(count_query, params)
    total = cursor.fetchone()['total']
    
    # 获取当前页数据
    cursor.execute(query + ' LIMIT ? OFFSET ?', params + [per_page, offset])
    students = cursor.fetchall()
    
    # 获取所有班级用于筛选
    cursor.execute('SELECT class_name FROM classes ORDER BY class_name')
    classes = cursor.fetchall()
    
    db.close()
    
    total_pages = (total + per_page - 1) // per_page
    
    return render_template('students.html',
                          students=students,
                          page=page,
                          total_pages=total_pages,
                          search=search,
                          class_filter=class_filter,
                          classes=classes)

@app.route('/students/add', methods=['GET', 'POST'])
@login_required
def add_student():
    """添加学生"""
    if request.method == 'POST':
        try:
            student_id = request.form.get('student_id', '').strip()
            name = request.form.get('name', '').strip()
            gender = request.form.get('gender', '').strip()
            age = request.form.get('age', '').strip()
            class_name = request.form.get('class_name', '').strip()
            phone = request.form.get('phone', '').strip()
            notes = request.form.get('notes', '').strip()
            
            # 验证必填字段
            if not all([student_id, name, gender, age, class_name]):
                flash('请填写所有必填字段', 'error')
                return redirect(url_for('add_student'))
            
            # 验证年龄
            try:
                age = int(age)
                if age < 1 or age > 100:
                    flash('年龄必须在1-100之间', 'error')
                    return redirect(url_for('add_student'))
            except ValueError:
                flash('年龄必须是数字', 'error')
                return redirect(url_for('add_student'))
            
            db = get_db()
            cursor = db.cursor()
            
            # 检查学号是否已存在
            cursor.execute('SELECT id FROM students WHERE student_id = ?', (student_id,))
            if cursor.fetchone():
                flash('学号已存在，请使用其他学号', 'error')
                db.close()
                return redirect(url_for('add_student'))
            
            # 获取班级ID
            cursor.execute('SELECT id FROM classes WHERE class_name = ?', (class_name,))
            class_row = cursor.fetchone()
            if not class_row:
                # 如果班级不存在，创建新班级
                cursor.execute('INSERT INTO classes (class_name) VALUES (?)', (class_name,))
                class_id = cursor.lastrowid
            else:
                class_id = class_row['id']
            
            # 插入学生信息
            cursor.execute('''
                INSERT INTO students (student_id, name, gender, age, class_id, phone, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (student_id, name, gender, age, class_id, phone, notes))
            
            db.commit()
            db.close()
            
            flash('学生信息添加成功！', 'success')
            return redirect(url_for('student_list'))
            
        except Exception as e:
            flash(f'添加失败：{str(e)}', 'error')
            return redirect(url_for('add_student'))
    
    # GET请求，显示添加表单
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT class_name FROM classes ORDER BY class_name')
    classes = cursor.fetchall()
    db.close()
    
    return render_template('add_student.html', classes=classes)

@app.route('/students/edit/<string:student_id>', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    """编辑学生信息"""
    db = get_db()
    cursor = db.cursor()
    
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            gender = request.form.get('gender', '').strip()
            age = request.form.get('age', '').strip()
            class_name = request.form.get('class_name', '').strip()
            phone = request.form.get('phone', '').strip()
            notes = request.form.get('notes', '').strip()
            
            # 验证必填字段
            if not all([name, gender, age, class_name]):
                flash('请填写所有必填字段', 'error')
                return redirect(url_for('edit_student', student_id=student_id))
            
            # 验证年龄
            try:
                age = int(age)
                if age < 1 or age > 100:
                    flash('年龄必须在1-100之间', 'error')
                    return redirect(url_for('edit_student', student_id=student_id))
            except ValueError:
                flash('年龄必须是数字', 'error')
                return redirect(url_for('edit_student', student_id=student_id))
            
            # 获取班级ID
            cursor.execute('SELECT id FROM classes WHERE class_name = ?', (class_name,))
            class_row = cursor.fetchone()
            if not class_row:
                # 如果班级不存在，创建新班级
                cursor.execute('INSERT INTO classes (class_name) VALUES (?)', (class_name,))
                class_id = cursor.lastrowid
            else:
                class_id = class_row['id']
            
            # 更新学生信息
            cursor.execute('''
                UPDATE students 
                SET name = ?, gender = ?, age = ?, class_id = ?, phone = ?, notes = ?
                WHERE student_id = ?
            ''', (name, gender, age, class_id, phone, notes, student_id))
            
            db.commit()
            db.close()
            
            flash('学生信息更新成功！', 'success')
            return redirect(url_for('student_list'))
            
        except Exception as e:
            flash(f'更新失败：{str(e)}', 'error')
            return redirect(url_for('edit_student', student_id=student_id))
    
    # GET请求，显示编辑表单
    cursor.execute('''
        SELECT s.*, c.class_name 
        FROM students s 
        JOIN classes c ON s.class_id = c.id
        WHERE s.student_id = ?
    ''', (student_id,))
    student = cursor.fetchone()
    
    if not student:
        flash('学生不存在', 'error')
        db.close()
        return redirect(url_for('student_list'))
    
    cursor.execute('SELECT class_name FROM classes ORDER BY class_name')
    classes = cursor.fetchall()
    
    db.close()
    
    return render_template('edit_student.html', student=student, classes=classes)

@app.route('/students/delete/<string:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    """删除学生"""
    try:
        db = get_db()
        cursor = db.cursor()
        
        # 检查学生是否存在
        cursor.execute('SELECT id FROM students WHERE student_id = ?', (student_id,))
        if not cursor.fetchone():
            flash('学生不存在', 'error')
            db.close()
            return redirect(url_for('student_list'))
        
        # 删除学生（级联删除成绩）
        cursor.execute('DELETE FROM students WHERE student_id = ?', (student_id,))
        db.commit()
        db.close()
        
        flash('学生删除成功！', 'success')
        return redirect(url_for('student_list'))
        
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'error')
        return redirect(url_for('student_list'))

# 班级管理相关路由
@app.route('/classes')
@login_required
def class_list():
    """班级列表"""
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute('''
        SELECT c.*, COUNT(s.id) as student_count
        FROM classes c
        LEFT JOIN students s ON c.id = s.class_id
        GROUP BY c.id
        ORDER BY c.class_name
    ''')
    classes = cursor.fetchall()
    
    db.close()
    
    return render_template('classes.html', classes=classes)

@app.route('/classes/add', methods=['POST'])
@login_required
def add_class():
    """添加班级"""
    class_name = request.form.get('class_name', '').strip()
    
    if not class_name:
        flash('班级名称不能为空', 'error')
        return redirect(url_for('class_list'))
    
    try:
        db = get_db()
        cursor = db.cursor()
        
        # 检查班级是否已存在
        cursor.execute('SELECT id FROM classes WHERE class_name = ?', (class_name,))
        if cursor.fetchone():
            flash('班级已存在', 'error')
            db.close()
            return redirect(url_for('class_list'))
        
        cursor.execute('INSERT INTO classes (class_name) VALUES (?)', (class_name,))
        db.commit()
        db.close()
        
        flash('班级添加成功！', 'success')
        return redirect(url_for('class_list'))
        
    except Exception as e:
        flash(f'添加失败：{str(e)}', 'error')
        return redirect(url_for('class_list'))

@app.route('/classes/delete/<int:class_id>', methods=['POST'])
@login_required
def delete_class(class_id):
    """删除班级"""
    try:
        db = get_db()
        cursor = db.cursor()
        
        # 检查班级是否有学生
        cursor.execute('SELECT COUNT(*) as count FROM students WHERE class_id = ?', (class_id,))
        student_count = cursor.fetchone()['count']
        
        if student_count > 0:
            flash('该班级还有学生，无法删除', 'error')
            db.close()
            return redirect(url_for('class_list'))
        
        cursor.execute('DELETE FROM classes WHERE id = ?', (class_id,))
        db.commit()
        db.close()
        
        flash('班级删除成功！', 'success')
        return redirect(url_for('class_list'))
        
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'error')
        return redirect(url_for('class_list'))

# 成绩管理相关路由
@app.route('/scores')
@login_required
def score_list():
    """成绩列表"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '').strip()
    class_filter = request.args.get('class', '')
    
    db = get_db()
    cursor = db.cursor()
    
    # 构建查询条件
    query = '''
        SELECT s.student_id, s.name, c.class_name, sc.chinese, sc.math, sc.english, sc.total, sc.created_at
        FROM scores sc
        JOIN students s ON sc.student_id = s.student_id
        JOIN classes c ON s.class_id = c.id
        WHERE 1=1
    '''
    params = []
    
    if search:
        query += ' AND (s.student_id LIKE ? OR s.name LIKE ?)'
        search_param = f'%{search}%'
        params.extend([search_param, search_param])
    
    if class_filter:
        query += ' AND c.class_name = ?'
        params.append(class_filter)
    
    query += ' ORDER BY sc.total DESC, sc.created_at DESC'
    
    # 分页
    per_page = 10
    offset = (page - 1) * per_page
    
    # 获取总记录数
    count_query = query.replace('SELECT s.student_id, s.name, c.class_name, sc.chinese, sc.math, sc.english, sc.total, sc.created_at', 
                               'SELECT COUNT(*) as total')
    cursor.execute(count_query, params)
    total = cursor.fetchone()['total']
    
    # 获取当前页数据
    cursor.execute(query + ' LIMIT ? OFFSET ?', params + [per_page, offset])
    scores = cursor.fetchall()
    
    # 获取所有班级用于筛选
    cursor.execute('SELECT class_name FROM classes ORDER BY class_name')
    classes = cursor.fetchall()
    
    db.close()
    
    total_pages = (total + per_page - 1) // per_page
    
    return render_template('scores.html',
                          scores=scores,
                          page=page,
                          total_pages=total_pages,
                          search=search,
                          class_filter=class_filter,
                          classes=classes)

@app.route('/scores/add', methods=['GET', 'POST'])
@login_required
def add_score():
    """添加成绩"""
    if request.method == 'POST':
        try:
            student_id = request.form.get('student_id', '').strip()
            chinese = request.form.get('chinese', '').strip()
            math = request.form.get('math', '').strip()
            english = request.form.get('english', '').strip()
            
            # 验证必填字段
            if not all([student_id, chinese, math, english]):
                flash('请填写所有必填字段', 'error')
                return redirect(url_for('add_score'))
            
            # 验证分数
            try:
                chinese = int(chinese)
                math = int(math)
                english = int(english)
                
                if not (0 <= chinese <= 100 and 0 <= math <= 100 and 0 <= english <= 100):
                    flash('分数必须在0-100之间', 'error')
                    return redirect(url_for('add_score'))
            except ValueError:
                flash('分数必须是数字', 'error')
                return redirect(url_for('add_score'))
            
            db = get_db()
            cursor = db.cursor()
            
            # 检查学生是否存在
            cursor.execute('SELECT id FROM students WHERE student_id = ?', (student_id,))
            if not cursor.fetchone():
                flash('学生不存在', 'error')
                db.close()
                return redirect(url_for('add_score'))
            
            # 检查成绩是否已存在
            cursor.execute('SELECT id FROM scores WHERE student_id = ?', (student_id,))
            if cursor.fetchone():
                flash('该学生已有成绩记录，请使用修改功能', 'error')
                db.close()
                return redirect(url_for('add_score'))
            
            # 插入成绩
            cursor.execute('''
                INSERT INTO scores (student_id, chinese, math, english)
                VALUES (?, ?, ?, ?)
            ''', (student_id, chinese, math, english))
            
            db.commit()
            db.close()
            
            flash('成绩添加成功！', 'success')
            return redirect(url_for('score_list'))
            
        except Exception as e:
            flash(f'添加失败：{str(e)}', 'error')
            return redirect(url_for('add_score'))
    
    # GET请求，显示添加表单
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT student_id, name FROM students ORDER BY student_id')
    students = cursor.fetchall()
    db.close()
    
    return render_template('add_score.html', students=students)

@app.route('/scores/edit/<string:student_id>', methods=['GET', 'POST'])
@login_required
def edit_score(student_id):
    """编辑成绩"""
    db = get_db()
    cursor = db.cursor()
    
    if request.method == 'POST':
        try:
            chinese = request.form.get('chinese', '').strip()
            math = request.form.get('math', '').strip()
            english = request.form.get('english', '').strip()
            
            # 验证必填字段
            if not all([chinese, math, english]):
                flash('请填写所有必填字段', 'error')
                return redirect(url_for('edit_score', student_id=student_id))
            
            # 验证分数
            try:
                chinese = int(chinese)
                math = int(math)
                english = int(english)
                
                if not (0 <= chinese <= 100 and 0 <= math <= 100 and 0 <= english <= 100):
                    flash('分数必须在0-100之间', 'error')
                    return redirect(url_for('edit_score', student_id=student_id))
            except ValueError:
                flash('分数必须是数字', 'error')
                return redirect(url_for('edit_score', student_id=student_id))
            
            # 检查成绩是否存在
            cursor.execute('SELECT id FROM scores WHERE student_id = ?', (student_id,))
            if not cursor.fetchone():
                flash('成绩记录不存在', 'error')
                db.close()
                return redirect(url_for('score_list'))
            
            # 更新成绩
            cursor.execute('''
                UPDATE scores 
                SET chinese = ?, math = ?, english = ?, updated_at = CURRENT_TIMESTAMP
                WHERE student_id = ?
            ''', (chinese, math, english, student_id))
            
            db.commit()
            db.close()
            
            flash('成绩更新成功！', 'success')
            return redirect(url_for('score_list'))
            
        except Exception as e:
            flash(f'更新失败：{str(e)}', 'error')
            return redirect(url_for('edit_score', student_id=student_id))
    
    # GET请求，显示编辑表单
    cursor.execute('''
        SELECT sc.*, s.name
        FROM scores sc
        JOIN students s ON sc.student_id = s.student_id
        WHERE sc.student_id = ?
    ''', (student_id,))
    score = cursor.fetchone()
    
    if not score:
        flash('成绩记录不存在', 'error')
        db.close()
        return redirect(url_for('score_list'))
    
    db.close()
    
    return render_template('edit_score.html', score=score)

@app.route('/scores/delete/<string:student_id>', methods=['POST'])
@login_required
def delete_score(student_id):
    """删除成绩"""
    try:
        db = get_db()
        cursor = db.cursor()
        
        # 检查成绩是否存在
        cursor.execute('SELECT id FROM scores WHERE student_id = ?', (student_id,))
        if not cursor.fetchone():
            flash('成绩记录不存在', 'error')
            db.close()
            return redirect(url_for('score_list'))
        
        cursor.execute('DELETE FROM scores WHERE student_id = ?', (student_id,))
        db.commit()
        db.close()
        
        flash('成绩删除成功！', 'success')
        return redirect(url_for('score_list'))
        
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'error')
        return redirect(url_for('score_list'))

# API接口
@app.route('/api/check_student_id/<string:student_id>')
@login_required
def check_student_id(student_id):
    """检查学号是否已存在"""
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT id FROM students WHERE student_id = ?', (student_id,))
    exists = cursor.fetchone() is not None
    db.close()
    
    return jsonify({'exists': exists})

# 应用启动
if __name__ == '__main__':
    # 确保数据库已初始化
    if not os.path.exists(app.config['DATABASE']):
        init_db()
        print(f"数据库已初始化：{app.config['DATABASE']}")
    
    print("学生管理系统启动中...")
    print("访问地址：http://127.0.0.1:5000")
    print("默认账号：admin")
    print("默认密码：123456")
    
    app.run(debug=True, host='0.0.0.0', port=5000)