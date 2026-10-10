# Deploy da Outbox Web Push

Este documento registra a arquitetura, configuracao e checklist de producao das notificacoes Web Push do BitsAgenda.

## 1. Arquitetura

Fluxo principal:

Evento de agenda -> Outbox PostgreSQL -> Cron/Executor -> Web Push -> Dispositivo do administrador

O envio nao acontece dentro da requisicao HTTP do cliente. O evento e persistido primeiro e processado de forma assincrona.

## 2. Eventos cobertos

- Novo agendamento
- Cancelamento pelo cliente
- Confirmacao de presenca pelo cliente
- Reagendamento pelo cliente

Tabela utilizada: outbox_push.

## 3. Componentes

- backend/routers/push_router.py
- backend/services/push_notification_service.py
- backend/services/push_outbox_service.py
- backend/scripts/executar_outbox_push.py
- frontend/js/pwa.js
- frontend/service-worker.js
- frontend/manifest-admin.webmanifest

## 4. Variaveis de ambiente da API

- APP_ENV=production
- DATABASE_URL
- VAPID_PUBLIC_KEY
- VAPID_PRIVATE_KEY
- VAPID_SUBJECT=mailto:contato@engenhariadebits.com.br

VAPID_PUBLIC_KEY e VAPID_PRIVATE_KEY devem pertencer ao mesmo par de chaves.

A chave privada nunca deve ser versionada.

backend/.env e ignorado pelo Git. backend/.env.example serve somente como referencia.

## 5. Banco de dados

Antes do lancamento, executar no banco de producao:

alembic upgrade head

Depois validar:

alembic current

No checkpoint realizado durante a Fatia 21, o head era c8b1e2f4a901.
Esse valor deve ser conferido novamente no deploy, pois novas migrations podem surgir.

## 6. Cron da Outbox Push

O render.yaml declara o servico gesto-app-push-outbox.

Executor:

python scripts/executar_outbox_push.py --limite 50

Agenda atual: a cada minuto.

Variaveis necessarias no Cron:

- DATABASE_URL
- APP_ENV=production
- VAPID_PRIVATE_KEY
- VAPID_SUBJECT

## 7. Importante sobre o deploy

A existencia do cron no render.yaml nao significa que ele ja esteja ativo no provedor.

Antes do lancamento confirmar:

- Blueprint/deploy sincronizado
- Cron gesto-app-push-outbox criado
- Cron habilitado
- DATABASE_URL configurada
- VAPID_PRIVATE_KEY configurada
- VAPID_SUBJECT configurada
- Executor finalizando sem erro

## 8. Validacao ponta a ponta

1. Entrar no painel administrativo.
2. Ativar notificacoes.
3. Confirmar a Push Subscription.
4. Gerar um evento de agendamento.
5. Confirmar que a requisicao termina sem esperar o Push.
6. Confirmar o evento pendente em outbox_push.
7. Aguardar ou executar o Cron.
8. Confirmar o evento como enviado.
9. Confirmar a notificacao no dispositivo.
10. Clicar na notificacao e validar a abertura da Agenda administrativa.

## 9. Confiabilidade

A Outbox Push possui controle de status, tentativas, claim de processamento, expiracao de claim, backoff, erro e estado esgotado.

Subscriptions expiradas ou removidas podem ser desativadas automaticamente.

As operacoes principais persistem a mudanca de negocio e o evento Push na mesma transacao.

## 10. Checklist de pre-lancamento

### Banco
- [ ] DATABASE_URL aponta para producao.
- [ ] alembic upgrade head executado.
- [ ] alembic current esta no head esperado.
- [ ] push_subscriptions existe.
- [ ] outbox_push existe.

### API
- [ ] APP_ENV=production.
- [ ] VAPID_PUBLIC_KEY configurada.
- [ ] VAPID_PRIVATE_KEY configurada.
- [ ] VAPID_SUBJECT configurada.
- [ ] Par VAPID validado.

### Cron
- [ ] gesto-app-push-outbox existe no provedor.
- [ ] Cron esta habilitado.
- [ ] DATABASE_URL configurada.
- [ ] VAPID_PRIVATE_KEY configurada.
- [ ] VAPID_SUBJECT configurada.
- [ ] Executor apresenta resultado saudavel.

### Frontend
- [ ] HTTPS ativo.
- [ ] Service Worker registrado.
- [ ] Permissao de notificacao funcionando.
- [ ] Subscription sincronizada.
- [ ] Notificacao chega em dispositivo real.
- [ ] Clique abre a Agenda administrativa.

### Seguranca
- [ ] backend/.env permanece fora do Git.
- [ ] Nenhuma chave privada VAPID esta versionada.
- [ ] Segredos ficam somente no provedor de deploy.

## 11. Testes relacionados

- backend/tests/test_http_push_subscriptions.py
- backend/tests/test_push_notification_service.py
- backend/tests/test_push_outbox_service.py
- backend/tests/test_push_outbox_delivery.py
- backend/tests/test_executar_outbox_push.py
- backend/tests/test_render_whatsapp_cron_contract.py
- backend/tests/test_pwa_instalacao_agendamento_frontend.py

## 12. Estado atual

A Fatia 21 esta concluida no codigo.

A ativacao efetiva em producao depende da aplicacao das migrations, configuracao das variaveis VAPID e ativacao real do Cron no provedor.
