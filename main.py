from flask import Flask, request, jsonify, render_template_string, redirect, url_for
import sqlite3
import logging

DATABASE = 'reviews.db'
ADMIN_PASSWORD = "сосал?"
SPAM_WORDS = ['спам', 'реклама', 'казино', 'ставки', 'обман']

app = Flask(__name__)

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with app.app_context():
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_user_id INTEGER NOT NULL,
                author_user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_user_id INTEGER NOT NULL,
                author_user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                proof TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()

@app.route('/review', methods=['POST'])
def add_review():
    data = request.get_json()
    if not data or not all(k in data for k in ['target_user_id', 'author_user_id', 'text']):
        return jsonify({"error": "Неполные данные"}), 400

    conn = get_db_connection()
    conn.execute('INSERT INTO reviews (target_user_id, author_user_id, text) VALUES (?, ?, ?)',
                 (data['target_user_id'], data['author_user_id'], data['text']))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

@app.route('/reviews/<int:user_id>', methods=['GET'])
def get_reviews(user_id):
    conn = get_db_connection()
    reviews = conn.execute('SELECT * FROM reviews WHERE target_user_id = ? ORDER BY timestamp DESC', (user_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in reviews])

@app.route('/info', methods=['POST'])
def add_info():
    data = request.get_json()
    if not data or not all(k in data for k in ['target_user_id', 'author_user_id', 'text', 'proof']):
        return jsonify({"error": "Неполные данные"}), 400

    text_lower = data['text'].lower()
    if any(word in text_lower for word in SPAM_WORDS):
        status = 'rejected'
    else:
        status = 'pending'

    conn = get_db_connection()
    conn.execute('INSERT INTO info (target_user_id, author_user_id, text, proof, status) VALUES (?, ?, ?, ?, ?)',
                 (data['target_user_id'], data['author_user_id'], data['text'], data['proof'], status))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "status": status})

@app.route('/info/<int:user_id>', methods=['GET'])
def get_info(user_id):
    conn = get_db_connection()
    info_items = conn.execute("SELECT * FROM info WHERE target_user_id = ? AND status = 'approved' ORDER BY timestamp DESC", (user_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in info_items])

ADMIN_PANEL_TEMPLATE = '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Админ-панель модерации</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; color: #333; }
        .navbar { background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); padding: 1rem 0; box-shadow: 0 2px 20px rgba(0,0,0,0.1); position: sticky; top: 0; z-index: 100; }
        .nav-container { max-width: 1200px; margin: 0 auto; padding: 0 2rem; display: flex; align-items: center; justify-content: space-between; }
        .logo { font-size: 1.5rem; font-weight: bold; color: #667eea; display: flex; align-items: center; gap: 0.5rem; }
        .stats { display: flex; gap: 2rem; align-items: center; }
        .stat-item { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem 1rem; background: rgba(102, 126, 234, 0.1); border-radius: 20px; color: #667eea; font-weight: 500; }
        .container { max-width: 1200px; margin: 2rem auto; padding: 0 2rem; }
        .login-container { display: flex; justify-content: center; align-items: center; min-height: 80vh; }
        .login-form { background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); padding: 3rem; border-radius: 20px; box-shadow: 0 20px 40px rgba(0,0,0,0.1); text-align: center; min-width: 400px; }
        .login-form h1 { color: #667eea; margin-bottom: 2rem; font-size: 2rem; }
        .login-form input[type="password"] { width: 100%; padding: 1rem; border: 2px solid #e1e5e9; border-radius: 10px; font-size: 1rem; margin-bottom: 1.5rem; transition: all 0.3s ease; background: rgba(255, 255, 255, 0.8); }
        .login-form input[type="password"]:focus { outline: none; border-color: #667eea; box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1); }
        .login-btn { width: 100%; padding: 1rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 10px; font-size: 1rem; font-weight: 600; cursor: pointer; transition: all 0.3s ease; text-transform: uppercase; letter-spacing: 1px; }
        .login-btn:hover { transform: translateY(-2px); box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3); }
        .section-header { background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); padding: 2rem; border-radius: 20px 20px 0 0; border-bottom: 3px solid #667eea; margin-bottom: 0; }
        .section-title { font-size: 1.8rem; color: #333; display: flex; align-items: center; gap: 1rem; }
        .section-subtitle { color: #666; margin-top: 0.5rem; font-size: 1rem; }
        .items-container { background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); border-radius: 0 0 20px 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.1); overflow: hidden; }
        .item { border-bottom: 1px solid #f0f0f0; padding: 2rem; transition: all 0.3s ease; position: relative; }
        .item:last-child { border-bottom: none; }
        .item:hover { background: rgba(102, 126, 234, 0.05); transform: translateX(5px); }
        .item-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1rem; }
        .user-info { display: flex; gap: 2rem; align-items: center; }
        .user-badge { background: linear-gradient(135deg, #667eea, #764ba2); color: white; padding: 0.5rem 1rem; border-radius: 20px; font-size: 0.9rem; font-weight: 600; display: flex; align-items: center; gap: 0.5rem; }
        .timestamp { color: #999; font-size: 0.9rem; display: flex; align-items: center; gap: 0.5rem; }
        .item-content { margin: 1.5rem 0; }
        .content-block { margin-bottom: 1rem; }
        .content-label { font-weight: 600; color: #555; margin-bottom: 0.5rem; display: flex; align-items: center; gap: 0.5rem; }
        .content-text { background: #f8f9fa; padding: 1rem; border-radius: 10px; border-left: 4px solid #667eea; line-height: 1.6; }
        .proof-link { color: #667eea; text-decoration: none; font-weight: 500; padding: 0.5rem 1rem; background: rgba(102, 126, 234, 0.1); border-radius: 20px; display: inline-flex; align-items: center; gap: 0.5rem; transition: all 0.3s ease; }
        .proof-link:hover { background: rgba(102, 126, 234, 0.2); transform: translateY(-1px); }
        .actions { display: flex; gap: 1rem; justify-content: flex-end; padding-top: 1rem; border-top: 1px solid #f0f0f0; }
        .btn { padding: 0.8rem 2rem; border: none; border-radius: 10px; font-weight: 600; text-decoration: none; display: inline-flex; align-items: center; gap: 0.5rem; cursor: pointer; transition: all 0.3s ease; text-transform: uppercase; letter-spacing: 0.5px; font-size: 0.9rem; }
        .btn-approve { background: linear-gradient(135deg, #28a745, #20c997); color: white; }
        .btn-approve:hover { transform: translateY(-2px); box-shadow: 0 5px 15px rgba(40, 167, 69, 0.3); }
        .btn-reject { background: linear-gradient(135deg, #dc3545, #e83e8c); color: white; }
        .btn-reject:hover { transform: translateY(-2px); box-shadow: 0 5px 15px rgba(220, 53, 69, 0.3); }
        .empty-state { text-align: center; padding: 4rem 2rem; color: #666; }
        .empty-state i { font-size: 4rem; color: #ccc; margin-bottom: 1rem; }
        .empty-state h3 { margin-bottom: 0.5rem; color: #555; }
        @media (max-width: 768px) { .container { padding: 0 1rem; margin: 1rem auto; } .nav-container { padding: 0 1rem; } .stats { flex-direction: column; gap: 1rem; } .user-info { flex-direction: column; gap: 1rem; align-items: flex-start; } .actions { flex-direction: column; } .btn { width: 100%; justify-content: center; } .login-form { min-width: auto; margin: 0 1rem; } }
        .pulse { animation: pulse 2s infinite; }
        @keyframes pulse { 0% { transform: scale(1); } 50% { transform: scale(1.05); } 100% { transform: scale(1); } }
        .fade-in { animation: fadeIn 0.5s ease-in; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
    </style>
</head>
<body>
    {% if not authenticated %}
        <div class="login-container">
            <div class="login-form fade-in">
                <div class="logo"><i class="fas fa-shield-alt"></i> Админ-панель</div>
                <h1>Вход в систему</h1>
                <form method="post">
                    <input type="password" name="password" placeholder="Введите пароль" required>
                    <button type="submit" class="login-btn"><i class="fas fa-sign-in-alt"></i> Войти</button>
                </form>
            </div>
        </div>
    {% else %}
        <nav class="navbar">
            <div class="nav-container">
                <div class="logo"><i class="fas fa-shield-alt"></i> Панель модерации</div>
                <div class="stats">
                    <div class="stat-item"><i class="fas fa-clock"></i> <span>{{ pending|length }} на модерации</span></div>
                    <div class="stat-item"><i class="fas fa-user-shield"></i> <span>Администратор</span></div>
                </div>
            </div>
        </nav>
        <div class="container">
            <div class="section-header fade-in">
                <div class="section-title"><i class="fas fa-exclamation-triangle {% if pending %}pulse{% endif %}"></i> Ожидают проверки</div>
                <div class="section-subtitle">Информация, требующая модерации перед публикацией</div>
            </div>
            <div class="items-container">
                {% for item in pending %}
                    <div class="item fade-in" style="animation-delay: {{ loop.index0 * 0.1 }}s">
                        <div class="item-header">
                            <div class="user-info">
                                <div class="user-badge"><i class="fas fa-user"></i> Целевой ID: {{ item['target_user_id'] }}</div>
                                <div class="user-badge"><i class="fas fa-edit"></i> Автор: {{ item['author_user_id'] }}</div>
                            </div>
                            <div class="timestamp"><i class="fas fa-calendar-alt"></i> {{ item['timestamp'] }}</div>
                        </div>
                        <div class="item-content">
                            <div class="content-block">
                                <div class="content-label"><i class="fas fa-comment-alt"></i> Информация:</div>
                                <div class="content-text">{{ item['text'] }}</div>
                            </div>
                            <div class="content-block">
                                <div class="content-label"><i class="fas fa-link"></i> Доказательство:</div>
                                <a href="{{ item['proof'] }}" target="_blank" class="proof-link"><i class="fas fa-external-link-alt"></i> Открыть ссылку</a>
                            </div>
                        </div>
                        <div class="actions">
                            <a href="/admin/moderate/{{ item['id'] }}/approved?password={{ password }}" class="btn btn-approve"><i class="fas fa-check"></i> Одобрить</a>
                            <a href="/admin/moderate/{{ item['id'] }}/rejected?password={{ password }}" class="btn btn-reject"><i class="fas fa-times"></i> Отклонить</a>
                        </div>
                    </div>
                {% else %}
                    <div class="empty-state">
                        <i class="fas fa-check-circle"></i>
                        <h3>Все проверено!</h3>
                        <p>Нет информации, ожидающей модерации</p>
                    </div>
                {% endfor %}
            </div>
        </div>
    {% endif %}
</body>
</html>
'''

@app.route('/admin', methods=['GET', 'POST'])
def admin_panel():
    password = request.form.get('password') or request.args.get('password')
    authenticated = password == ADMIN_PASSWORD

    pending_items = []
    if authenticated:
        conn = get_db_connection()
        pending_items = conn.execute("SELECT * FROM info WHERE status = 'pending' ORDER BY timestamp ASC").fetchall()
        conn.close()

    return render_template_string(
        ADMIN_PANEL_TEMPLATE,
        pending=[dict(row) for row in pending_items],
        authenticated=authenticated,
        password=password
    )

@app.route('/admin/moderate/<int:item_id>/<string:status>')
def moderate_info(item_id, status):
    password = request.args.get('password')
    if password != ADMIN_PASSWORD:
        return jsonify({"error": "Неверный пароль"}), 403

    if status not in ['approved', 'rejected']:
        return jsonify({"error": "Неверный статус"}), 400

    conn = get_db_connection()
    conn.execute('UPDATE info SET status = ? WHERE id = ?', (status, item_id))
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin_panel', password=password))

if __name__ == '__main__':
    init_db()
    
    log = logging.getLogger('werkzeug')
    log.setLevel(logging.ERROR)
    
    app.run(host='0.0.0.0', port=3225, debug=True)
