# Deploy do Frontend — BitsAgenda

## Aplicacao

O frontend atual do BitsAgenda e composto por HTML, CSS e JavaScript estaticos.

Diretorio publicado:
frontend/

Pagina principal:
frontend/index.html

Principais interfaces:

index.html
cadastro.html
admin.html
agendamento.html
meus-agendamentos.html
saas.html

## Configuracao da API

A URL da API e definida em:

frontend/js/config.js

Em desenvolvimento:

http://127.0.0.1:8010

Em producao, a URL sera alterada somente depois que o novo backend estiver publicado e validado.

Destino planejado:

https://api.bitsagenda.com.br

Nao altere a URL de producao antes que o novo backend esteja operacional.

## Dominios planejados

https://bitsagenda.com.br
https://app.bitsagenda.com.br

Separacao planejada:

bitsagenda.com.br
Marketing, SEO e aquisicao.

app.bitsagenda.com.br
Aplicacao, login e paineis.

## Hospedagem

O frontend pode ser publicado em CDN ou plataforma de frontend estatico.

A escolha definitiva deve considerar:

- HTTPS automatico
- dominio personalizado
- CDN
- cache
- disponibilidade
- deploy via Git
- baixo custo
- boa latencia no Brasil

## PWA

Antes da publicacao definitiva validar:

- manifests
- service worker
- icones
- instalacao
- modo offline
- URLs absolutas
- cache
- atualizacao de versao

## SEO

As paginas publicas devem ter:

- title
- meta description
- canonical
- Open Graph
- robots.txt
- sitemap.xml
- structured data quando aplicavel

## Checklist

- novo backend publicado
- API validada
- frontend/js/config.js atualizado
- dominio configurado
- HTTPS ativo
- CORS liberado no backend
- manifests validados
- service worker validado
- paginas publicas testadas
- Search Console configurado
- analytics e consentimento LGPD configurados
