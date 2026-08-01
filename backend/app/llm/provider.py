from typing import Protocol, TypeVar

from pydantic import BaseModel


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class LLMProvider(Protocol):
    @property
    def model(self) -> str:
        ...

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[ResponseModel],
    ) -> ResponseModel:
        ...
