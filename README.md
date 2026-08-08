
# IA Trade v1.3 Server Edition

## O que faz
- Motor de simulação roda no servidor, não no navegador.
- Pode continuar rodando mesmo com o celular bloqueado/fechado, desde que o servidor esteja online.
- Salva operações em SQLite.
- Painel web mobile.
- Endpoints:
  - GET /api/status
  - GET /api/trades
  - POST /api/start
  - POST /api/stop
  - POST /api/reset

## Rodar localmente
```bash
pip install flask
python app.py
```
Abra:
http://127.0.0.1:8000

## Hospedar
Pode ser hospedado em Render, Railway, Fly.io, VPS, etc.
Enquanto o servidor estiver online, a simulação continua executando.

## Importante
É apenas DEMO/simulação. Não envia ordens reais.
