from abc import ABC, abstractmethod
from typing import Any, Dict

class VMService(ABC):
    @abstractmethod
    def create_vm(self, params: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def delete_vm(self, params: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def list_vms(self, params: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def estimate_vm_cost(self, params: Dict[str, Any]) -> Dict[str, Any]:
        pass