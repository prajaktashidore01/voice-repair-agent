"""RAG: answers questions only from data/faq.md and data/price_list.csv.

Search -> answer -> check. If any step fails, the answer is None and the question goes to a person.
"""
import csv
import re

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import ROOT
from .models import FaqAnswer
from .understanding import ModelError

MIN_SCORE = 0.22  # below this, nothing in the documents is close to the question
PRICE_WORDS = re.compile(r"cost|price|charge|fee|how much|₹|rupee|kitn[ae]|paise|kharch|कितन|खर्च|कीमत|चार्ज|दाम", re.I)

ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Answer a customer's question using only the documents below. If none of them directly answers this exact question, "
               "set found to false. Never estimate a price. The visit charge is not the cost of a repair.\n\nDocuments:\n{documents}"),
    ("human", "Language: {language}\nQuestion: {question}"),
])


class LocalEmbeddings(Embeddings):
    """Letter-group TF-IDF vectors. No download or API, copes with spelling and with Hindi, and is easy to explain.
    Swap in any LangChain embedding model here if the FAQ grows."""

    def __init__(self, texts: list[str]):
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(texts)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.vectorizer.transform(texts).toarray().tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def load_documents() -> list[Document]:
    documents = []
    for block in (ROOT / "data" / "faq.md").read_text(encoding="utf-8").split("\n## ")[1:]:
        name, *lines = block.strip().splitlines()
        fields = dict(line.split(": ", 1) for line in lines if ": " in line)
        documents.append(Document(page_content=fields["question"], metadata={
            "id": name.strip(), "en": fields["en"], "hi": fields["hi"], "topic": fields.get("topic", "")}))
    with (ROOT / "data" / "price_list.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            documents.append(Document(page_content=f"{row['service']} price, {row['topic']}", metadata={
                "id": "price: " + row["service"], "topic": f"{row['service']}, {row['topic']}",
                "en": f"{row['service']} costs ₹{row['price_inr']}.", "hi": f"{row['service']} का दाम ₹{row['price_inr']} है।"}))
    return documents


class Faq:
    def __init__(self, llm=None):
        documents = load_documents()
        self.store = InMemoryVectorStore(LocalEmbeddings([d.page_content for d in documents]))
        self.store.add_documents(documents)
        self.chain = None
        if llm is not None:
            self.chain = (ANSWER_PROMPT | llm.with_structured_output(FaqAnswer, method="function_calling")).with_config(run_name="answer_from_faq")

    def answer(self, question: str, language: str) -> dict:
        """Returns {"answer": str | None, "source": str | None}."""
        nothing = {"answer": None, "source": None}
        hits = [doc for doc, score in self.store.similarity_search_with_score(question, k=3) if score >= MIN_SCORE]
        # The question must name the document's topic when (a) it is about money, so that "How much will the
        # repair cost?" never gets some other price, or (b) there is no model to judge whether the hit really fits.
        if PRICE_WORDS.search(question) or self.chain is None:
            hits = [d for d in hits if any(t.strip().lower() in question.lower() for t in d.metadata["topic"].split(",") if t.strip())]
        if not hits:
            return nothing
        if self.chain is None:
            return {"answer": hits[0].metadata[language], "source": hits[0].metadata["id"]}
        try:
            result: FaqAnswer = self.chain.invoke({
                "documents": "\n".join(f"[{d.metadata['id']}] {d.metadata['en']}" for d in hits), "language": language, "question": question})
        except Exception as error:
            raise ModelError(f"{type(error).__name__}: {error}") from error
        source = next((d for d in hits if result and d.metadata["id"] == result.source_id), None)
        if not (result and result.found and source):
            return nothing
        # Every number in the answer must be in the document it came from.
        if set(re.findall(r"\d+", result.answer.replace(",", ""))) - set(re.findall(r"\d+", source.metadata["en"])):
            return nothing
        return {"answer": result.answer, "source": result.source_id}
