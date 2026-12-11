# Deploy do Backend — BitsAgenda

## Aplicacao

Framework: FastAPI

Diretorio raiz:
backend

Instalacao:
pip install -r requirements.txt

Inicializacao:
uvicorn main:app --host 0.0.0.0 --port $PORT

Health check:
/health

## Requisitos de producao

O backend do BitsAgenda deve utilizar PostgreSQL em producao.

SQLite e permitido apenas em desenvolvimento e testes locais.

Variaveis principais:

APP_ENV=production
DATABASE_URL=
DATABASE_DIRECT_URL=
JWT_SECRET_KEY=
CORS_ORIGINS=
BACKEND_PUBLIC_URL=
FRONTEND_PUBLIC_URL=
FRONTEND_BASE_URL=
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_STORAGE_BUCKET=branding
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
VAPID_SUBJECT=mailto:contato@engenhariadebits.com.br

Consulte backend/.env.example para a lista completa.

## Banco de dados

Antes de iniciar a aplicacao em uma nova infraestrutura:

alembic upgrade head

Em producao, a aplicacao recusa inicializacao com SQLite.

## Storage

Uploads de branding devem utilizar Supabase Storage em producao.

O fallback local em uploads/ fica restrito a desenvolvimento e testes.

## URLs planejadas

https://bitsagenda.com.br
https://app.bitsagenda.com.br
https://api.bitsagenda.com.br

As URLs definitivas so devem ser configuradas depois que os servicos estiverem publicados e validados.

## CORS

CORS_ORIGINS deve conter apenas origens autorizadas em producao.

Exemplo futuro:

https://bitsagenda.com.br,https://app.bitsagenda.com.br

## Checklist

- PostgreSQL configurado
- Alembic atualizado
- APP_ENV=production
- JWT configurado
- Supabase Storage configurado
- CORS configurado
- URLs publicas configuradas
- Stripe configurado
- Webhooks configurados
- VAPID configurado
- /health respondendo
- testes automatizados verdes
