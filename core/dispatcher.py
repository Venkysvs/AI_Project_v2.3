from services.aws_ec2 import AWSVMService
from services.aws_vpc import AWSVPCService
from services.azure_vm import AzureVMService
from services.azure_vpc import AzureVPCService
from services.gcp_vm import GCPVMService
from services.gcp_vpc import GCPVPCService

def handle_request(intent, params):
    """
    Handle requests by routing to the appropriate service based on intent and provider.
    
    Args:
        intent (str): The detected intent (create_vm, delete_vm, list_vm, estimate_cost, create_vpc)
        params (dict): Parameters extracted from user input
        
    Returns:
        str: Response from the service
    """
    provider = params.get("Provider")

    # If provider missing, ask user
    if not provider:
        provider = input("🤖 🌐 Which cloud provider do you want? (AWS / Azure / GCP): ")
        provider = provider.strip().lower()
        params["Provider"] = provider.upper()

    # Route to appropriate service based on provider
    if provider.lower() == "aws":
        return _handle_aws_request(intent, params)
    elif provider.lower() == "azure":
        return _handle_azure_request(intent, params)
    elif provider.lower() == "gcp":
        return _handle_gcp_request(intent, params)
    else:
        return f"❌ Unknown provider '{provider}'. Please choose from AWS, Azure, or GCP."

def _handle_aws_request(intent, params):
    """Handle AWS requests by routing to VM or VPC service"""
    if intent == "create_vpc":
        svc = AWSVPCService()
        return svc.create_vpc(params)
    elif intent == "create_vm":
        svc = AWSVMService()
        return svc.create_vm(params)
    elif intent == "list_vm":
        svc = AWSVMService()
        return svc.list_vms(params)
    elif intent == "delete_vm":
        svc = AWSVMService()
        return svc.delete_vm(params)
    elif intent == "estimate_cost":
        svc = AWSVMService()
        return svc.estimate_vm_cost(params)
    else:
        return f"❌ Unsupported intent '{intent}' for AWS. Supported intents: create_vm, delete_vm, list_vm, estimate_cost, create_vpc."

def _handle_azure_request(intent, params):
    """Handle Azure requests"""
    if intent == "create_vpc":
        svc = AzureVPCService()
        return svc.create_vpc(params)
    else:
        svc = AzureVMService()
        return f"🌐 Azure integration for '{intent}' is still in progress and will be available soon."

def _handle_gcp_request(intent, params):
    """Handle GCP requests"""
    if intent == "create_vpc":
        svc = GCPVPCService()
        return svc.create_vpc(params)
    else:
        svc = GCPVMService()
        return f"🌐 GCP integration for '{intent}' is still in progress and will be available soon."