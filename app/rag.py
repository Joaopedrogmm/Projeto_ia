import re
import unicodedata
from pathlib import Path
from pypdf import PdfReader
from docx import Document as DocxDocument
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SUPPORTED = {".pdf", ".txt", ".md", ".docx", ".csv"}

PORTUGUESE_STOP_WORDS = {
    "a", "as", "ao", "aos", "o", "os", "um", "uma", "uns", "umas",
    "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "para", "por", "com", "e", "ou", "que", "qual", "quais", "como",
    "quando", "onde", "é", "são", "há", "tem", "me", "se", "sobre",
    "eu", "vocês", "voce", "meu", "minha", "isso", "essa", "esse",
    "gostaria", "queria", "saber", "pode", "poderia", "faco", "faz",
    "bom", "boa", "dia", "tarde", "noite", "oi", "ola", "alo",
}

FAQ_ALIASES = {
    "horas": "horario", "horarios": "horario", "funciona": "atendimento",
    "atende": "atendimento", "atendem": "atendimento", "abre": "atendimento",
    "faltar": "falta", "faltas": "falta", "faltou": "falta",
    "ausencia": "falta", "justificar": "falta", "justifica": "falta",
    "matricular": "matricula", "matriculo": "matricula", "inscrever": "matricula",
    "inscricao": "matricula", "rematricular": "matricula",
    "documento": "documentos", "docs": "documentos", "papeis": "documentos",
    "mensalidade": "mensalidade", "mensalidades": "mensalidade", "valor": "mensalidade",
    "preco": "mensalidade", "custa": "mensalidade", "pagamento": "mensalidade",
    "taxa": "mensalidade",
}

DOCUMENT_TERMS = {"documento", "documentos", "documentacao", "rg", "cpf", "certidao", "endereco", "historico"}
MATERIAL_TERMS = {"material", "materiais", "caderno", "cadernos", "lapis", "borracha", "estojo", "lista"}
UNIFORM_TERMS = {"uniforme"}
VISIT_TERMS = {"visita", "visitas", "visitar", "visitacao", "agendar", "conhecer", "conheca", "conheco"}
LAB_TERMS = {"laboratorio", "laboratorios", "seco", "umido"}

def question_intent(question: str) -> str | None:
    """Classify school FAQ questions before relevance scoring."""
    terms = set(_search_terms(question))
    if terms & VISIT_TERMS:
        return "visit"
    if terms & DOCUMENT_TERMS:
        return "documents"
    if terms & MATERIAL_TERMS:
        return "materials"
    if terms & UNIFORM_TERMS:
        return "uniform"
    if terms & LAB_TERMS:
        return "labs"
    return None

def _faq_intents(text: str) -> set[str]:
    terms = set(_search_terms(text))
    intents = set()
    if terms & DOCUMENT_TERMS: intents.add("documents")
    if terms & MATERIAL_TERMS: intents.add("materials")
    if terms & UNIFORM_TERMS: intents.add("uniform")
    if terms & VISIT_TERMS: intents.add("visit")
    if terms & LAB_TERMS: intents.add("labs")
    return intents

def _search_terms(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFD", text.lower())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    tokens = re.findall(r"[a-z0-9]+", normalized)
    return [FAQ_ALIASES.get(token, token) for token in tokens if token not in PORTUGUESE_STOP_WORDS and len(token) > 1]

def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    if suffix == ".docx":
        return "\n".join(p.text for p in DocxDocument(str(path)).paragraphs)
    return path.read_text(encoding="utf-8", errors="ignore")

def chunk_text(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    chunks, start = [], 0
    while start < len(clean):
        chunks.append(clean[start:start + size])
        start += max(1, size - overlap)
    return chunks

def document_chunks(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    """Keep FAQ question/answer pairs together so retrieval can return one answer."""
    if "**Pergunta:**" in text and "**Resposta:**" in text:
        entries = re.split(r"(?=^\*\*Pergunta:\*\*)", text, flags=re.MULTILINE)
        faq_entries = [
            re.sub(r"\s+", " ", entry).strip()
            for entry in entries
            if "**Pergunta:**" in entry and "**Resposta:**" in entry
        ]
        if faq_entries:
            return faq_entries
    return chunk_text(text, size=size, overlap=overlap)

def retrieve(question: str, documents: list[tuple[str, str]], top_k: int = 1) -> list[dict]:
    intent = question_intent(question)
    chunks, labels, searchable_texts = [], [], []
    for filename, text in documents:
        for chunk in document_chunks(text):
            question_match = re.search(r"\*\*Pergunta:\*\*\s*(.*?)(?=\s*\*\*Resposta:\*\*|$)", chunk, re.IGNORECASE)
            answer_match = re.search(r"\*\*Resposta:\*\*\s*(.*?)(?=\s*\*\*Fonte:\*\*|$)", chunk, re.IGNORECASE)
            if question_match:
                faq_question = question_match.group(1)
                faq_answer = answer_match.group(1) if answer_match else ""
                if intent and intent not in _faq_intents(f"{faq_question} {faq_answer}"):
                    continue
                searchable_text = f"{faq_question} {faq_question} {faq_answer}"
            else:
                if intent and intent not in _faq_intents(chunk):
                    continue
                searchable_text = chunk
            chunks.append(chunk)
            labels.append(filename)
            searchable_texts.append(searchable_text)
    if not searchable_texts:
        return []
    query_terms = set(_search_terms(question))
    if not query_terms:
        return []
    search_documents = [" ".join(_search_terms(text)) for text in searchable_texts]
    normalized_question = " ".join(_search_terms(question))
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=30000, sublinear_tf=True)
    matrix = vectorizer.fit_transform(search_documents + [normalized_question])
    scores = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
    indexes = scores.argsort()[::-1][:top_k]
    results = []
    for i in indexes:
        overlap = query_terms.intersection(search_documents[i].split())
        if scores[i] < 0.05 or not overlap:
            continue
        results.append({"source": labels[i], "text": chunks[i], "score": float(scores[i])})
    return results
