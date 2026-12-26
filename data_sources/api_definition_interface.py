from abc import ABC, abstractmethod
from pydantic_core import core_schema, CoreSchema
from pydantic import GetCoreSchemaHandler
from typing import Any

from .api_handler_interface import APIHandlerInterface


class APIDefinitionInterface(ABC):
    @property
    @abstractmethod
    def identifier(self) -> str:
        pass

    @property
    @abstractmethod
    def readable_name(self) -> str:
        pass

    @property
    @abstractmethod
    def handler(self) -> type[APIHandlerInterface]:
        pass


    def __eq__(self, other: object) -> bool:
        if not isinstance(other, APIDefinitionInterface):
            return NotImplemented
        return self.identifier == other.identifier


    @classmethod
    def __get_pydantic_core_schema__(cls, source_type: Any,
                                     handler: GetCoreSchemaHandler) -> CoreSchema:
        return core_schema.is_instance_schema(cls)
