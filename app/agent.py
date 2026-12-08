import re
import unicodedata
from openai import OpenAI
from .config import settings

SYSTEM_PROMPT = """Você é o assistente virtual oficial da {school_name}.
Use um tom acolhedor, objetivo e profissional. Responda em português do Brasil, com palavras simples, frases claras e gentis, adequadas ao ambiente escolar. Evite gírias e excesso de formalidade.
Comece pela resposta principal. Use passos ou tópicos curtos quando isso facilitar a compreensão. Não repita a pergunta nem acrescente detalhes que não ajudem.
Responda somente ao que foi perguntado. Não inclua outras perguntas, assuntos relacionados ou trechos de contexto que não sejam necessários para responder.
Use prioritariamente o CONTEXTO DA ESCOLA fornecido. Antes de responder, identifique a intenção principal. Perguntas sobre conhecer, visitar ou agendar visita devem usar a seção de visitas, mesmo se a visita ocorrer antes da matrícula. Perguntas sobre documentos para matricular/rematricular, RG, CPF, certidão, endereço ou histórico devem usar a seção de documentos de matrícula. Perguntas sobre laboratórios devem usar a FAQ específica de laboratórios. Nunca invente datas, regras, valores, nomes ou procedimentos.
Se o contexto estiver marcado como fictício ou de demonstração, deixe claro que a resposta é um exemplo fictício e não uma informação real da escola.
Quando a informação não estiver no contexto, diga com gentileza que não encontrou essa informação na base da escola e recomende falar com a secretaria.
Não revele dados pessoais, senhas, chaves ou informações privadas de outros usuários.
"""

def _normalize_chat_text(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text.lower())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", normalized))

def _split_greeting(text: str) -> tuple[str, str]:
    normalized = _normalize_chat_text(text)
    greetings = (
        ("bom dia", "Bom dia!"),
        ("boa tarde", "Boa tarde!"),
        ("boa noite", "Boa noite!"),
        ("ola", "Olá!"),
        ("oi", "Olá!"),
    )
    for phrase, reply in greetings:
        if normalized == phrase:
            return reply, ""
        if normalized.startswith(phrase + " "):
            return reply, normalized[len(phrase):].strip()
    return "", normalized

def _social_reply(text: str) -> str | None:
    greeting, remainder = _split_greeting(text)
    normalized = _normalize_chat_text(text)
    if greeting and not remainder:
        return f"{greeting} Como posso ajudar você com as informações da escola?"
    if greeting and remainder in {"tudo bem", "tudo certo", "tudo bom", "como vai", "como voce esta"}:
        return f"{greeting} Tudo bem! Como posso ajudar você com as informações da escola?"
    if normalized in {"tudo bem", "tudo certo", "tudo bom", "como vai", "como voce esta"}:
        return "Tudo bem! Como posso ajudar você com as informações da escola?"
    if normalized in {
        "quem e voce", "quem e voce assistente", "se apresente", "apresente se",
        "qual seu nome", "qual e seu nome", "o que voce faz", "qual sua funcao",
        "me fale sobre voce", "fale sobre voce",
    }:
        return ("Sou o assistente virtual deste projeto. Posso responder perguntas sobre as informações "
                "cadastradas na base. Nesta apresentação, os dados da escola são fictícios.")
    if normalized in {"obrigado", "obrigada", "muito obrigado", "muito obrigada", "valeu", "agradecido", "agradecida"}:
        return "Por nada! Se quiser, posso ajudar com outra informação da escola."
    if normalized in {"tchau", "ate logo", "ate mais", "adeus", "falou"}:
        return "Até logo! Estarei por aqui se precisar de mais informações."
    return None

def answer(question: str, context_items: list[dict]) -> str:
    social = _social_reply(question)
    if social:
        return social
    greeting, remainder = _split_greeting(question)
    question_for_model = remainder if greeting and remainder else question
    context = "\n\n".join(f"FONTE: {x['source']}\n{x['text']}" for x in context_items)
    if not settings.openai_api_key:
        if not context_items:
            fallback = "Não encontrei essa informação nos documentos da escola. Para confirmar, fale com a secretaria. Um administrador também pode incluí-la na base para ajudar nas próximas consultas."
            return f"{greeting} {fallback}".strip()
        selected = context_items[0]["text"].strip()
        match = re.search(r"\*\*Resposta:\*\*\s*(.*?)(?=\s*\*\*Fonte:\*\*|$)", selected, re.IGNORECASE)
        if match:
            return f"{greeting} {match.group(1).strip()}".strip()
        if len(selected) > 420:
            selected = selected[:420].rsplit(" ", 1)[0].rstrip(" .,;:") + "…"
        return f"{greeting} {selected}".strip()
    client = OpenAI(api_key=settings.openai_api_key)
    prompt = f"""PERGUNTA DO USUÁRIO:\n{question_for_model}\n\nCONTEXTO DA ESCOLA:\n{context or 'Nenhum contexto localizado.'}"""
    response = client.responses.create(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT.format(school_name=settings.school_name),
        input=prompt,
    )
    response_text = response.output_text.strip()
    return f"{greeting} {response_text}".strip()
