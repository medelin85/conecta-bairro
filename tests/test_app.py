import tempfile
import unittest
from pathlib import Path
from app import create_app, valid_request

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=create_app({'TESTING':True,'DATABASE':str(Path(self.tmp.name)/'test.db'),'ADMIN_PASSWORD':'teste-local-123'})
        self.client=self.app.test_client()
    def tearDown(self): self.tmp.cleanup()
    def post(self,path,**data):
        with self.client.session_transaction() as s: data['csrf']=s['csrf']
        return self.client.post(path,data=data,follow_redirects=True)
    def test_validacao(self):
        self.assertTrue(valid_request('1','Outros','Teste'))
        self.assertFalse(valid_request('1','Outros',' '))
    def test_fluxo(self):
        self.assertEqual(self.client.get('/').status_code,302)
        self.client.get('/login')
        self.post('/login',nome='admin',senha='teste-local-123')
        self.post('/moradores',nome='Morador fictício')
        response=self.post('/nova',morador='1',categoria='Outros',descricao='Demanda fictícia')
        self.assertIn(b'Demanda fict',response.data)
        self.assertIn(b'Pendente',response.data)
        response=self.post('/demandas/1/status',status='Em andamento')
        self.assertIn(b'Status atualizado',response.data)
        self.post('/sair')
        self.assertEqual(self.client.get('/demandas').status_code,302)
    def test_filtro_status(self):
        self.client.get('/login')
        self.post('/login',nome='admin',senha='teste-local-123')
        self.post('/moradores',nome='Morador fictício')
        self.post('/nova',morador='1',categoria='Outros',descricao='Demanda A')
        self.post('/nova',morador='1',categoria='Outros',descricao='Demanda B')
        self.post('/demandas/1/status',status='Em andamento')
        response=self.client.get('/demandas',query_string={'status':'Em andamento'})
        self.assertIn(b'Demanda A',response.data)
        self.assertNotIn(b'Demanda B',response.data)
    def test_alto_contraste(self):
        self.client.get('/login')
        self.post('/login',nome='admin',senha='teste-local-123')
        response=self.post('/contraste',destino='painel')
        self.assertIn(b'class="alto-contraste"',response.data)
        self.assertIn(b'aria-pressed="true"',response.data)
        self.assertIn(b'class="alto-contraste"',self.client.get('/nova').data)
        response=self.post('/contraste',destino='nova')
        self.assertIn(b'aria-pressed="false"',response.data)
    def test_demo_consulta(self):
        self.app.config['DEMO_MODE']=True
        self.assertEqual(self.client.get('/health').status_code,200)
        self.client.get('/login')
        self.post('/demo')
        self.assertEqual(self.client.get('/demandas').status_code,200)
        self.assertEqual(self.post('/moradores',nome='Teste').status_code,403)
