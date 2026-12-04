# Conecta Bairro
MVP acadêmico de gestão de demandas comunitárias. Dados de demonstração devem ser fictícios. Validação externa ainda pendente.

## Executar
Python 3.12: `python -m pip install -r requirements.txt`. Defina `ADMIN_PASSWORD` (mínimo 8 caracteres) e `SECRET_KEY` por variáveis de ambiente. Execute `python app.py` e acesse http://localhost:5000 com usuário `admin` e a senha configurada na primeira inicialização. Para hospedagem, use servidor WSGI, HTTPS=1 e volume persistente em DATABASE_PATH. Não publique o banco ou as credenciais.

## Testes
`python -m unittest discover -s tests -v`

## Escopo
Cadastro de moradores, registro e consulta de demandas, alteração de status. Comunicados são evolução desejável. Validação externa, desempenho e revisão independente ainda devem ser realizadas.

## Demonstração pública no Render
Build: `pip install -r requirements.txt`; start: `gunicorn 'app:create_app()' --bind 0.0.0.0:$PORT --workers 1`. Configure `HTTPS=1`, `DEMO_MODE=1` e um banco exclusivo em `DATABASE_PATH`. O botão de demonstração oferece consulta e alto contraste, sem autorização para alterar registros. A versão gratuita usa armazenamento temporário; não deve receber dados reais. O endpoint `/health` permite verificar a disponibilidade. Para implantação com dados reais, desative DEMO_MODE, configure autenticação e armazenamento persistente e valide os controles restantes.
