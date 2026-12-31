from typing import Any

from app.config import Settings
from app.rag import _get_embeddings, get_chat_model


def evaluate_answer(
    question: str,
    answer: str,
    contexts: list[str],
    reference: str,
    settings: Settings,
) -> dict[str, float]:
    if not contexts:
        raise ValueError("At least one retrieved context is required for evaluation.")
    if not question.strip() or not answer.strip() or not reference.strip():
        raise ValueError("Question, answer, and reference answer must not be empty.")

    from datasets import Dataset
    from ragas import evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

    dataset = Dataset.from_dict(
        {
            "question": [question],
            "answer": [answer],
            "contexts": [contexts],
            "ground_truth": [reference],
        }
    )
    result: Any = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=LangchainLLMWrapper(get_chat_model(settings)),
        embeddings=LangchainEmbeddingsWrapper(_get_embeddings(settings)),
    )
    scores = result.scores[0]
    return {str(metric): float(score) for metric, score in scores.items()}
