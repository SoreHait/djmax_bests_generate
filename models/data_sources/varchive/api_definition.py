from ..api_definition_interface import APIDefinitionInterface
from .api_handler import VAAPIHandler


class VAAPIDefinition(APIDefinitionInterface):
    @property
    def identifier(self) -> str:
        return "varchive"

    @property
    def readable_name(self) -> str:
        return "V-Archive"

    @property
    def handler(self) -> type[VAAPIHandler]:
        return VAAPIHandler
