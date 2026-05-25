import sqlite3
import json
import os
import random
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

DB_NAME = 'wrong_questions.db'


def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            question TEXT NOT NULL,
            wrong_answer TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            reason TEXT NOT NULL,
            mastered INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def send_html(self, content, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(content.encode('utf-8'))

    def read_body(self):
        content_length = int(self.headers.get('Content-Length', 0))
        return self.rfile.read(content_length).decode('utf-8')

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/' or path == '/index.html':
            with open('index.html', 'r', encoding='utf-8') as f:
                self.send_html(f.read())
            return

        if path == '/api/questions':
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute('SELECT id, subject, question, mastered, created_at FROM questions ORDER BY subject, created_at DESC')
            rows = c.fetchall()
            conn.close()
            questions = [dict(row) for row in rows]
            self.send_json(questions)
            return

        if path == '/api/questions/random':
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute('SELECT id, subject, question FROM questions WHERE mastered = 0')
            rows = c.fetchall()
            conn.close()
            if not rows:
                self.send_json({'mistake': None, 'message': '没有未掌握的错题了，全部掌握了！'})
                return
            question = dict(random.choice(rows))
            self.send_json({'mistake': question, 'message': ''})
            return

        if path.startswith('/api/questions/') and path.endswith('/answer'):
            qid = path.split('/')[-2]
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute('SELECT wrong_answer, correct_answer, reason FROM questions WHERE id = ?', (qid,))
            row = c.fetchone()
            conn.close()
            if not row:
                self.send_json({'error': '题目不存在'}, 404)
                return
            self.send_json(dict(row))
            return

        self.send_json({'error': 'Not Found'}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/questions':
            try:
                data = json.loads(self.read_body())
            except json.JSONDecodeError:
                self.send_json({'error': 'Invalid JSON'}, 400)
                return

            required = ['subject', 'question', 'wrong_answer', 'correct_answer', 'reason']
            if not all(k in data for k in required):
                self.send_json({'error': '缺少必要字段'}, 400)
                return

            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute('''
                INSERT INTO questions (subject, question, wrong_answer, correct_answer, reason)
                VALUES (?, ?, ?, ?, ?)
            ''', (data['subject'], data['question'], data['wrong_answer'],
                  data['correct_answer'], data['reason']))
            conn.commit()
            qid = c.lastrowid
            conn.close()

            self.send_json({'id': qid, 'status': 'success'}, 201)
            return

        self.send_json({'error': 'Not Found'}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/questions/'):
            qid = path.split('/')[-1]
            try:
                data = json.loads(self.read_body())
            except json.JSONDecodeError:
                self.send_json({'error': 'Invalid JSON'}, 400)
                return

            if 'mastered' not in data:
                self.send_json({'error': '缺少 mastered 字段'}, 400)
                return

            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute('UPDATE questions SET mastered = ? WHERE id = ?',
                      (1 if data['mastered'] else 0, qid))
            conn.commit()
            updated = c.rowcount > 0
            conn.close()

            if updated:
                self.send_json({'status': 'success'})
            else:
                self.send_json({'error': '题目不存在'}, 404)
            return

        self.send_json({'error': 'Not Found'}, 404)

    def log_message(self, format, *args):
        pass


def main():
    init_db()
    port = 8080
    server = HTTPServer(('localhost', port), RequestHandler)
    print(f'错题收集器已启动: http://localhost:{port}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止')
        server.server_close()


if __name__ == '__main__':
    main()
