import json
import re
from types import UnionType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, ValidationError

from app.core.exceptions import InvalidLLMJsonError, InvalidLLMResponseError
from app.llm.provider import ResponseModel


_whitespace_pattern = re.compile(r"\s+")
MAX_OUTPUT_ITEM_CHARS = 1000


def _nested_model(annotation: Any) -> type[BaseModel] | None:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation

    origin = get_origin(annotation)
    if origin in (list, tuple, set):
        args = get_args(annotation)
        return _nested_model(args[0]) if args else None
    if origin in (Union, UnionType):
        for argument in get_args(annotation):
            model = _nested_model(argument)
            if model is not None:
                return model
    return None


def _clean_value(value: Any, annotation: Any) -> Any:
    if isinstance(value, str):
        cleaned = _whitespace_pattern.sub(" ", value).strip()
        if len(cleaned) > MAX_OUTPUT_ITEM_CHARS:
            raise InvalidLLMResponseError("A provider output item is excessively long.")
        return cleaned
    if isinstance(value, list):
        nested = _nested_model(annotation)
        if nested is not None:
            return [_filter_model_fields(item, nested) for item in value]
        return [_clean_value(item, Any) for item in value]
    if isinstance(value, dict):
        nested = _nested_model(annotation)
        return _filter_model_fields(value, nested) if nested is not None else value
    return value


def _filter_model_fields(data: Any, model: type[BaseModel]) -> Any:
    if not isinstance(data, dict):
        return data
    return {
        name: _clean_value(data[name], field.annotation)
        for name, field in model.model_fields.items()
        if name in data
    }


def parse_structured_output(
    content: str, response_schema: type[ResponseModel]
) -> ResponseModel:
    if "```" in content:
        raise InvalidLLMJsonError("Markdown code fences are not allowed.")
    try:
        raw_data = json.loads(content)
    except (json.JSONDecodeError, TypeError) as exc:
        raise InvalidLLMJsonError("The provider returned invalid JSON.") from exc
    if not isinstance(raw_data, dict):
        raise InvalidLLMResponseError("The provider response must be a JSON object.")

    filtered_data = _filter_model_fields(raw_data, response_schema)
    try:
        return response_schema.model_validate(filtered_data)
    except ValidationError as exc:
        raise InvalidLLMResponseError(
            "The provider response does not match the required schema."
        ) from exc
