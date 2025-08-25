import re

def parse_intent(text):
    """
    NLP parser that detects intents for VM and VPC operations.
    """
    text = text.lower()
    intent = None
    params = {}

    # VPC-specific intent detection (check this first)
    if "vpc" in text or "virtual private cloud" in text:
        if "create" in text or "launch" in text or "deploy" in text:
            intent = "create_vpc"
    # VM-related intents
    elif "create" in text or "launch" in text or "deploy" in text:
        intent = "create_vm"
    elif "delete" in text or "terminate" in text or "remove" in text:
        intent = "delete_vm"
    elif "list" in text or "show" in text or "get" in text:
        intent = "list_vm"
    elif "cost" in text or "price" in text or "estimate" in text:
        intent = "estimate_cost"

    # Cloud provider
    if "aws" in text or "amazon" in text:
        params["Provider"] = "AWS"
    elif "azure" in text:
        params["Provider"] = "Azure"
    elif "gcp" in text or "google" in text:
        params["Provider"] = "GCP"

    # Region
    match = re.search(r"(us|eu|ap|sa|ca|af|me)-\w+-\d", text)
    if match:
        params["Region"] = match.group(0)

    # VPC-specific parameters
    if intent == "create_vpc":
        # Extract number of AZs
        az_match = re.search(r'(\d+)\s*availability\s*zone', text)
        if az_match:
            params["az_count"] = int(az_match.group(1))
        else:
            az_match = re.search(r'(\d+)\s*az', text)
            if az_match:
                params["az_count"] = int(az_match.group(1))
        
        # Extract number of private subnets
        private_match = re.search(r'(\d+)\s*private\s*subnet', text)
        if private_match:
            params["private_subnet_count"] = int(private_match.group(1))
        
        # Extract number of public subnets
        public_match = re.search(r'(\d+)\s*public\s*subnet', text)
        if public_match:
            params["public_subnet_count"] = int(public_match.group(1))

    # Instance type (for VM operations)
    match = re.search(r"(t2|t3|m5|c5)\.\w+", text)
    if match:
        params["InstanceType"] = match.group(0)

    # OS (for VM operations)
    if "amazon linux" in text:
        params["OS"] = "Amazon Linux"
    elif "ubuntu" in text:
        params["OS"] = "Ubuntu"
    elif "windows" in text:
        params["OS"] = "Windows"

    # Count extraction for create_vm and estimate_cost
    if intent in ["create_vm", "estimate_cost"]:
        # Look for number patterns followed by vm/instance/server
        count_match = re.search(r'\b(\d+)\s*(?:vm|instance|server)s?\b', text)
        if count_match:
            params["count"] = int(count_match.group(1))
        else:
            # Also handle simple numbers before vm
            count_match = re.search(r'\b(\d+)\s+vm\b', text)
            if count_match:
                params["count"] = int(count_match.group(1))

    # Hours extraction for estimate_cost
    if intent == "estimate_cost":
        # Look for hours patterns
        hours_match = re.search(r'(\d+)\s*hours?', text)
        if hours_match:
            params["hours"] = int(hours_match.group(1))
        else:
            # Also handle "for X hours"
            hours_match = re.search(r'for\s+(\d+)\s*hours?', text)
            if hours_match:
                params["hours"] = int(hours_match.group(1))

    # State filtering for list_vm
    if intent == "list_vm":
        if "all" in text or "every" in text:
            params["state"] = "all"
        elif "running" in text or "active" in text:
            params["state"] = "running"
        elif "stopped" in text or "halted" in text or "inactive" in text:
            params["state"] = "stopped"

    return intent, params