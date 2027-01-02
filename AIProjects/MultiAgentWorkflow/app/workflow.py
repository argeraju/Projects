import logging
from typing import Any, Protocol, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.config import GroqConfigurationError, Settings
from app.models import (
    AnalysisOutput,
    AnalysisRun,
    ResearchOutput,
    ReviewOutput,
)
from app.prompts import (
    ANALYSIS_SYSTEM_PROMPT,
    RESEARCH_SYSTEM_PROMPT,
    REVIEW_SYSTEM_PROMPT,
)

logger = logging.getLogger(__name__)


class StructuredChatModel(Protocol):
    def with_structured_output(self, schema: type[BaseModel], method: str) -> Any: ...


class WorkflowState(TypedDict):
    source_text: str
    research: ResearchOutput | None
    analysis: AnalysisOutput | None
    review: ReviewOutput | None


class WorkflowExecutionError(RuntimeError):
    """Raised when one of the model-backed workflow agents fails."""


def _create_chat_model(settings: Settings):
    settings.require_groq_configuration()
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.groq_model,
        base_url=settings.groq_api_base_url,
        api_key=settings.groq_api_key,
        temperature=0,
        request_timeout=settings.request_timeout_seconds,
        max_retries=settings.max_retries,
    )


def build_workflow(chat_model: StructuredChatModel):
    research_model = chat_model.with_structured_output(
        ResearchOutput,
        method="function_calling",
    )
    analysis_model = chat_model.with_structured_output(
        AnalysisOutput,
        method="function_calling",
    )
    review_model = chat_model.with_structured_output(
        ReviewOutput,
        method="function_calling",
    )

    def research_agent(state: WorkflowState) -> dict[str, ResearchOutput]:
        try:
            result = research_model.invoke(
                [
                    SystemMessage(
                        content=RESEARCH_SYSTEM_PROMPT
                    ),
                    HumanMessage(content=f"SOURCE DOCUMENT:\n{state['source_text']}"),
                ]
            )
            return {"research": ResearchOutput.model_validate(result)}
        except Exception as error:
            logger.exception("Research agent failed")
            raise WorkflowExecutionError("The research agent could not complete.") from error

    def analysis_agent(state: WorkflowState) -> dict[str, AnalysisOutput]:
        research = state["research"]
        if research is None:
            raise WorkflowExecutionError("Research results are missing.")
        try:
            result = analysis_model.invoke(
                [
                    SystemMessage(
                        content=ANALYSIS_SYSTEM_PROMPT
                    ),
                    HumanMessage(
                        content=(
                            f"SOURCE DOCUMENT:\n{state['source_text']}\n\n"
                            f"EXTRACTED FACTS:\n{research.model_dump_json()}"
                        )
                    ),
                ]
            )
            return {"analysis": AnalysisOutput.model_validate(result)}
        except Exception as error:
            logger.exception("Analysis agent failed")
            raise WorkflowExecutionError("The analysis agent could not complete.") from error

    def review_agent(state: WorkflowState) -> dict[str, ReviewOutput]:
        analysis = state["analysis"]
        if analysis is None:
            raise WorkflowExecutionError("Analysis results are missing.")
        try:
            result = review_model.invoke(
                [
                    SystemMessage(
                        content=REVIEW_SYSTEM_PROMPT
                    ),
                    HumanMessage(
                        content=(
                            f"SOURCE DOCUMENT:\n{state['source_text']}\n\n"
                            f"SUMMARY TO VERIFY:\n{analysis.model_dump_json()}"
                        )
                    ),
                ]
            )
            return {"review": ReviewOutput.model_validate(result)}
        except Exception as error:
            logger.exception("Review agent failed")
            raise WorkflowExecutionError("The review agent could not complete.") from error

    graph = StateGraph(WorkflowState)
    graph.add_node("research", research_agent)
    graph.add_node("analysis", analysis_agent)
    graph.add_node("review", review_agent)
    graph.add_edge(START, "research")
    graph.add_edge("research", "analysis")
    graph.add_edge("analysis", "review")
    graph.add_edge("review", END)
    return graph.compile()


def analyze_document(text: str, settings: Settings | None = None) -> AnalysisRun:
    if not text.strip():
        raise ValueError("The document must contain non-whitespace text.")
    try:
        model = _create_chat_model(settings or Settings.from_env())
    except GroqConfigurationError:
        raise
    except Exception as error:
        logger.exception("Could not initialize Groq")
        raise WorkflowExecutionError(
            "The Groq model could not be initialized."
        ) from error
    result = build_workflow(model).invoke(
        {
            "source_text": text,
            "research": None,
            "analysis": None,
            "review": None,
        }
    )
    if result["research"] is None or result["analysis"] is None or result["review"] is None:
        raise WorkflowExecutionError("The workflow ended without all agent results.")
    return AnalysisRun(
        research=result["research"],
        analysis=result["analysis"],
        review=result["review"],
    )
