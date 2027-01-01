from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import Settings


def get_embeddings(settings: Settings) -> GoogleGenerativeAIEmbeddings:
    """The embedding model used everywhere in DocuMind (text → vector)."""
    return GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        google_api_key=settings.google_api_key,
    )
