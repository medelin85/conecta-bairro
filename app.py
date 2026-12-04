import os
import secrets
import sqlite3
from pathlib import Path
from flask import Flask, g, session, request, redirect, url_for, render_template, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

CATEGORIES = ('Iluminação pública', 'Limpeza urbana', 'Manutenção de vias', 'Outros')
STATUSES = ('Pendente', 'Em andamento', 'Concluída')

def valid_request(morador, categoria, descricao):
    return str(morador).isdigit() and categoria in CATEGORIES and 0 < len(descricao.strip()) <= 1000

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32), DATABASE=os.environ.get('DATABASE_PATH', str(Path(app.instance_path) / 'bairro.db')), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('HTTPS') == '1', DEMO_MODE=os.environ.get('DEMO_MODE') == '1', MAX_CONTENT_LENGTH=16384)
    if config: app.config.update(config)
    def db():
        if 'db' not in g:
            g.db = sqlite3.connect(app.config['DATABASE'])
            g.db.row_factory = sqlite3.Row
            g.db.execute('PRAGMA foreign_keys=ON')
        return g.db
    @app.teardown_appcontext
    def close(error):
        if 'db' in g: g.db.close()
    Path(app.config['DATABASE']).parent.mkdir(parents=True, exist_ok=True)
    with app.app_context():
        db().executescript('''CREATE TABLE IF NOT EXISTS usuarios(id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL, senha TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS moradores(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, telefone TEXT, endereco TEXT, data_cadastro TEXT DEFAULT CURRENT_DATE);
        CREATE TABLE IF NOT EXISTS solicitacoes(id INTEGER PRIMARY KEY, id_morador INTEGER NOT NULL REFERENCES moradores(id), categoria TEXT NOT NULL, descricao TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Pendente','Em andamento','Concluída')), data_registro TEXT DEFAULT CURRENT_DATE);
        CREATE TABLE IF NOT EXISTS comunicados(id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, conteudo TEXT NOT NULL, data_publicacao TEXT DEFAULT CURRENT_DATE);
        CREATE INDEX IF NOT EXISTS idx_solicitacoes_status ON solicitacoes(status);
        CREATE INDEX IF NOT EXISTS idx_solicitacoes_categoria ON solicitacoes(categoria);
        CREATE INDEX IF NOT EXISTS idx_solicitacoes_morador ON solicitacoes(id_morador);''')
        password = app.config.get('ADMIN_PASSWORD') or os.environ.get('ADMIN_PASSWORD')
        if password and len(password) >= 8:
            db().execute('INSERT OR IGNORE INTO usuarios(nome,senha) VALUES (?,?)', ('admin',generate_password_hash(password,method='scrypt')))
            db().commit()
        if app.config['DEMO_MODE'] and not db().execute('SELECT id FROM moradores LIMIT 1').fetchone():
            db().execute('INSERT INTO moradores(nome) VALUES (?)',('Morador fictício',))
            ident=db().execute('SELECT id FROM moradores LIMIT 1').fetchone()[0]
            db().execute('INSERT INTO solicitacoes(id_morador,categoria,descricao,status) VALUES (?,?,?,?)',(ident,'Iluminação pública','Lâmpada apagada na rua fictícia.','Pendente'))
            db().commit()
    @app.before_request
    def protect():
        if 'csrf' not in session: session['csrf'] = secrets.token_hex(32)
        if request.method == 'POST' and not secrets.compare_digest(session['csrf'], request.form.get('csrf','')): abort(400)
        if request.endpoint not in ('login','static','health','demo') and not session.get('user'): return redirect(url_for('login'))
        if session.get('user') == 'demo' and (not app.config['DEMO_MODE'] or (request.method == 'POST' and request.endpoint not in ('contraste','logout'))): abort(403)
    @app.get('/health')
    def health():
        db().execute('SELECT 1').fetchone()
        return 'OK', 200
    @app.post('/demo')
    def demo():
        if not app.config['DEMO_MODE']: abort(404)
        session.clear(); session['user']='demo'; return redirect(url_for('painel'))
    @app.after_request
    def headers(response):
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; form-action 'self'; frame-ancestors 'none'"
        response.headers['Cache-Control'] = 'no-store'
        return response
    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            row = db().execute('SELECT * FROM usuarios WHERE nome=?',(request.form.get('nome',''),)).fetchone()
            if row and check_password_hash(row['senha'],request.form.get('senha','')):
                session.clear(); session['user']=row['id']; return redirect(url_for('painel'))
            flash('Credenciais inválidas.')
        return render_template('page.html',page='login')
    @app.post('/sair')
    def logout():
        session.clear(); return redirect(url_for('login'))
    @app.post('/contraste')
    def contraste():
        session['alto_contraste'] = not session.get('alto_contraste', False)
        dest = request.form.get('destino', 'painel')
        return redirect(url_for(dest if dest in ('painel','moradores','nova','demandas') else 'painel'))
    @app.get('/')
    def painel():
        counts = {s:db().execute('SELECT count(*) FROM solicitacoes WHERE status=?',(s,)).fetchone()[0] for s in STATUSES}
        return render_template('page.html',page='painel',counts=counts)
    @app.route('/moradores',methods=['GET','POST'])
    def moradores():
        if request.method == 'POST':
            nome=request.form.get('nome','').strip()
            if not nome or len(nome)>120: flash('Informe um nome válido.')
            else:
                db().execute('INSERT INTO moradores(nome,telefone,endereco) VALUES (?,?,?)',(nome,request.form.get('telefone','')[:30],request.form.get('endereco','')[:200])); db().commit(); flash('Morador cadastrado.')
                return redirect(url_for('moradores'))
        return render_template('page.html',page='moradores',rows=db().execute('SELECT * FROM moradores ORDER BY nome').fetchall())
    @app.route('/nova',methods=['GET','POST'])
    def nova():
        if request.method=='POST':
            m=request.form.get('morador',''); c=request.form.get('categoria',''); d=request.form.get('descricao','')
            if valid_request(m,c,d) and db().execute('SELECT id FROM moradores WHERE id=?',(m,)).fetchone():
                db().execute('INSERT INTO solicitacoes(id_morador,categoria,descricao,status) VALUES (?,?,?,?)',(m,c,d.strip(),'Pendente')); db().commit(); flash('Solicitação registrada com sucesso.'); return redirect(url_for('demandas'))
            flash('Selecione um morador, categoria e descrição válida.')
        return render_template('page.html',page='nova',rows=db().execute('SELECT * FROM moradores ORDER BY nome').fetchall(),categories=CATEGORIES)
    @app.get('/demandas')
    def demandas():
        status=request.args.get('status',''); categoria=request.args.get('categoria','')
        rows=db().execute('SELECT s.*,m.nome FROM solicitacoes s JOIN moradores m ON m.id=s.id_morador WHERE (?=\'\' OR s.status=?) AND (?=\'\' OR s.categoria=?) ORDER BY s.id DESC LIMIT 100',(status,status,categoria,categoria)).fetchall()
        return render_template('page.html',page='demandas',rows=rows,statuses=STATUSES,categories=CATEGORIES)
    @app.post('/demandas/<int:ident>/status')
    def atualizar(ident):
        status=request.form.get('status')
        if status not in STATUSES: abort(400)
        if not db().execute('UPDATE solicitacoes SET status=? WHERE id=?',(status,ident)).rowcount: abort(404)
        db().commit(); flash('Status atualizado.'); return redirect(url_for('demandas'))
    return app

if __name__ == '__main__':
    create_app().run()
