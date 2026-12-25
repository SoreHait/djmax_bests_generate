from ..api_definition_interface import APIDefinitionInterface
from .api_handler import XHAPIHandler


class XHAPIDefinition(APIDefinitionInterface):
    @property
    def identifier(self) -> str:
        return "xh"

    @property
    def readable_name(self) -> str:
        return "鳕烩查分器"

    @property
    def handler(self) -> type[XHAPIHandler]:
        return XHAPIHandler
