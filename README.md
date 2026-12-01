# Agente IA Escolar com Voz e Avatar

Projeto web completo (MVP funcional) com:

- Login e senha com sessão segura por cookie JWT;
- Usuários comuns e administradores;
- Chat por texto;
- Comando por voz no navegador (Web Speech API);
- Avatar animado nos estados ouvindo, pensando e falando;
- Resposta falada pelo navegador em português;
- Painel administrativo;
- Upload de PDF, DOCX, TXT, MD e CSV;
- RAG: consulta aos documentos da escola antes de responder;
- Histórico de conversa em SQLite;
- Integração opcional com OpenAI Responses API;
- Docker e execução local.

## Importante: “treinar com dados da escola”

A primeira versão usa **RAG**, não treinamento permanente do modelo. Os documentos ficam na base local, são pesquisados a cada pergunta e o conteúdo relevante é enviado ao modelo. Para escolas, isso costuma ser mais seguro, barato e fácil de atualizar do que fine-tuning. Fine-tuning poderá ser acrescentado depois para estilo ou tarefas muito específicas, mas não deve ser a primeira opção para guardar regulamentos e informações que mudam.

## Como executar no Windows

1. Instale Python 3.12.
2. Extraia a pasta.
3. Abra o terminal dentro dela.
4. Crie o ambiente:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

5. Acesse `http://localhost:8000`.
6. Login inicial: `admin` / `admin123`.
7. Entre em **Administração** e envie os documentos da escola.

## Ativar respostas completas com IA

Abra `.env` e preencha:

```env
OPENAI_API_KEY=sua_chave_aqui
OPENAI_MODEL=gpt-4.1-mini
```

Sem chave, o sistema continua funcionando em modo demonstrativo: pesquisa a base e mostra trechos relevantes.

## Executar com Docker

```bash
cp .env.example .env
docker compose up --build
```

## Voz

O reconhecimento de voz usa o recurso do navegador. O Chrome/Edge normalmente oferece melhor compatibilidade. O navegador pedirá permissão para usar o microfone. Em produção, publique com HTTPS.

## Segurança antes de produção

- Troque `SECRET_KEY` e a senha inicial;
- Use PostgreSQL em vez de SQLite para múltiplos usuários;
- Use HTTPS;
- Defina perfis e permissões por setor;
- Estabeleça política LGPD, retenção e consentimento;
- Não envie dados sensíveis de alunos sem base legal e controles adequados;
- Adicione logs de auditoria, backup e recuperação;
- Faça revisão humana das respostas antes de uso em decisões pedagógicas ou disciplinares.

## Estrutura

```text
app/
  main.py          rotas, login, chat e administração
  agent.py         integração com o modelo
  rag.py           leitura, divisão e busca nos documentos
  database.py      usuários, documentos e histórico
  security.py      senha e token
  templates/       telas HTML
  static/          interface, voz e avatar
  data/            banco e uploads
```
