from abc import ABC, abstractmethod
from typing import Any, Dict

class VPCService(ABC):
    @abstractmethod
    def create_vpc(self, params: Dict[str, Any]) -> Dict[str, Any]:
        pass